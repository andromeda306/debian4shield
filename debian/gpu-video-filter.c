/* Headless GPU video-filter stage only: no compressed decode or encoding.
 * Hardware mode requires explicit GM20B render node. Software mode is CI only.
 * Measures CPU upload + BT.709 shader + nearest resize + full RGBA readback.
 */
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <gbm.h>
#include <fcntl.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

static void require(int ok, const char *message)
{
    if (!ok) { fprintf(stderr, "FAIL: %s (EGL 0x%x, GL 0x%x)\n", message, eglGetError(), glGetError()); exit(1); }
}
static int number(const char *s, int maximum)
{
    char *end; long value = strtol(s, &end, 10);
    require(*s && !*end && value > 0 && value <= maximum, "invalid numeric argument");
    return (int)value;
}
static double seconds(void)
{
    struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec / 1e9;
}
static GLuint shader(GLenum type, const char *source)
{
    GLuint s = glCreateShader(type); GLint ok;
    glShaderSource(s, 1, &source, NULL); glCompileShader(s);
    glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
    if (!ok) { char log[4096]; glGetShaderInfoLog(s, sizeof(log), NULL, log); fprintf(stderr, "%s\n", log); }
    require(ok, "shader compilation"); return s;
}
static int compare(const void *a, const void *b)
{
    double x = *(const double *)a, y = *(const double *)b;
    return (x > y) - (x < y);
}
static unsigned char channel(float v)
{
    if (v < 0) v = 0;
    if (v > 1) v = 1;
    return (unsigned char)lroundf(v * 255);
}
static void check_pixel(const unsigned char *p, int yvalue)
{
    float y = 1.16438356f * (yvalue - 16) / 255.0f;
    float u = (100 - 128) / 255.0f, v = (140 - 128) / 255.0f;
    unsigned char expected[] = {channel(y + 1.792741f*v),
        channel(y - .2132486f*u - .5329093f*v), channel(y + 2.1124018f*u), 255};
    for (int i = 0; i < 4; ++i)
        require(abs((int)p[i] - expected[i]) <= 3, "BT.709 known-answer mismatch");
}
int main(int argc, char **argv)
{
    if (argc < 7 || argc > 10) {
        fprintf(stderr, "usage: %s RENDER_NODE|--software-check W H OUT_W OUT_H FRAMES [--stdin-nv12] [--dump-first-rgba PATH]\n", argv[0]);
        return 64;
    }
    int software = !strcmp(argv[1], "--software-check");
    require(software || !strncmp(argv[1], "/dev/dri/renderD", 16), "explicit render node required");
    int w=number(argv[2],4096), h=number(argv[3],4096);
    int ow=number(argv[4],4096), oh=number(argv[5],4096), frames=number(argv[6],240);
    require(!(w%2 || h%2 || ow%2 || oh%2), "dimensions must be even");
    int input = 0; const char *dump = NULL;
    for (int arg = 7; arg < argc; ++arg) {
        if (!strcmp(argv[arg], "--stdin-nv12") && !input) input = 1;
        else if (!strcmp(argv[arg], "--dump-first-rgba") && !dump && arg + 1 < argc)
            dump = argv[++arg];
        else require(0, "unknown or duplicate option");
    }
    int fd = -1;
    struct gbm_device *gbm = NULL;
    if (!software) {
        fd = open(argv[1], O_RDWR | O_CLOEXEC);
        require(fd >= 0, "open explicit render node");
        gbm = gbm_create_device(fd);
        require(gbm != NULL, "GBM render device");
    }
    PFNEGLGETPLATFORMDISPLAYEXTPROC platform =
        (PFNEGLGETPLATFORMDISPLAYEXTPROC)eglGetProcAddress("eglGetPlatformDisplayEXT");
    require(platform != NULL, "EGL platform extension");
    EGLDisplay display = platform(software ? EGL_PLATFORM_SURFACELESS_MESA :
                                 EGL_PLATFORM_GBM_KHR, gbm, NULL);
    require(display != EGL_NO_DISPLAY && eglInitialize(display, NULL, NULL), "EGL initialize");
    require(eglBindAPI(EGL_OPENGL_ES_API), "bind GLES API");
    const EGLint attributes[] = {EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT,
        EGL_SURFACE_TYPE, 0, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_NONE};
    EGLConfig config;
    EGLint count;
    require(eglChooseConfig(display, attributes, &config, 1, &count) && count, "EGL config");
    const EGLint context_attributes[] = {EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE};
    EGLContext context = eglCreateContext(display, config, EGL_NO_CONTEXT, context_attributes);
    require(context != EGL_NO_CONTEXT, "GLES context");
    require(eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, context), "surfaceless context");
    const char *renderer = (const char *)glGetString(GL_RENDERER);
    require(renderer != NULL, "renderer string");
    fprintf(stderr, "Renderer: %s\n", renderer);
    fflush(stdout);
    if (!software) {
        require(!strstr(renderer, "llvmpipe") && !strstr(renderer, "softpipe") &&
                !strstr(renderer, "lavapipe"), "refuse software rendering");
        require(strstr(renderer, "GM20B") || strstr(renderer, "NV12B") ||
                strstr(renderer, "gm20b"), "require Shield GM20B identity");
    }

    const char *vs="attribute vec2 p; varying vec2 uv; void main(){ uv=(p+1.0)*0.5; gl_Position=vec4(p,0.,1.); }";
    const char *fs="precision highp float; varying vec2 uv; uniform sampler2D ytex; uniform sampler2D uvtex; uniform vec2 source_size; uniform vec2 output_size; void main(){ vec2 pixel=floor(gl_FragCoord.xy*source_size/output_size); vec2 ycoord=(pixel+0.5)/source_size; vec2 ccoord=(floor(pixel*0.5)+0.5)/(source_size*0.5); float y=1.16438356*(texture2D(ytex,ycoord).r-16.0/255.0); vec4 c=texture2D(uvtex,ccoord); float u=c.r-128.0/255.0; float v=c.a-128.0/255.0; gl_FragColor=vec4(y+1.792741*v,y-.2132486*u-.5329093*v,y+2.1124018*u,1.); }";
    GLuint vertex=shader(GL_VERTEX_SHADER,vs), fragment=shader(GL_FRAGMENT_SHADER,fs);
    GLuint program=glCreateProgram(); GLint ok;
    glAttachShader(program,vertex); glAttachShader(program,fragment);
    glBindAttribLocation(program,0,"p"); glLinkProgram(program); glGetProgramiv(program,GL_LINK_STATUS,&ok);
    require(ok,"shader link"); glUseProgram(program);
    glUniform1i(glGetUniformLocation(program,"ytex"),0);
    glUniform1i(glGetUniformLocation(program,"uvtex"),1);
    glUniform2f(glGetUniformLocation(program,"source_size"),w,h);
    glUniform2f(glGetUniformLocation(program,"output_size"),ow,oh);
    const GLfloat vertices[]={-1,-1,1,-1,-1,1,1,1}; GLuint vbo;
    glGenBuffers(1,&vbo); glBindBuffer(GL_ARRAY_BUFFER,vbo);
    glBufferData(GL_ARRAY_BUFFER,sizeof(vertices),vertices,GL_STATIC_DRAW);
    glVertexAttribPointer(0,2,GL_FLOAT,GL_FALSE,0,0); glEnableVertexAttribArray(0);
    glPixelStorei(GL_UNPACK_ALIGNMENT,1); glPixelStorei(GL_PACK_ALIGNMENT,1);
    GLuint textures[3], fbo; glGenTextures(3,textures);
    for(int i=0;i<3;++i){
        glActiveTexture(GL_TEXTURE0+i); glBindTexture(GL_TEXTURE_2D,textures[i]);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
        GLenum fmt=i==0?GL_LUMINANCE:i==1?GL_LUMINANCE_ALPHA:GL_RGBA;
        glTexImage2D(GL_TEXTURE_2D,0,fmt,i==0?w:i==1?w/2:ow,
                     i==0?h:i==1?h/2:oh,0,fmt,GL_UNSIGNED_BYTE,NULL);
    }
    glGenFramebuffers(1,&fbo); glBindFramebuffer(GL_FRAMEBUFFER,fbo);
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,textures[2],0);
    require(glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE,"framebuffer");
    glViewport(0,0,ow,oh);
    size_t ybytes=(size_t)w*h, nvbytes=ybytes*3/2, rgba_bytes=(size_t)ow*oh*4;
    unsigned char *nv=malloc(nvbytes), *rgba=malloc(rgba_bytes);
    require(nv && rgba,"frame allocation");
    double times[240], total=0, pipeline_start=0;
    double upload_total=0, draw_total=0, readback_total=0;
    /* Four known-answer warmups always run, including before real stdin input. */
    for(int frame=-4;frame<frames;++frame){
        int yvalue=32+((frame+4)*17)%190;
        if(frame==0)pipeline_start=seconds();
        if(frame>=0 && input) require(fread(nv,1,nvbytes,stdin)==nvbytes,"incomplete NV12 frame");
        else {
            memset(nv,yvalue,ybytes);
            for(size_t n=ybytes;n<nvbytes;n+=2){nv[n]=100;nv[n+1]=140;}
        }
        double start=seconds();
        glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D,textures[0]);
        glTexSubImage2D(GL_TEXTURE_2D,0,0,0,w,h,GL_LUMINANCE,GL_UNSIGNED_BYTE,nv);
        glActiveTexture(GL_TEXTURE1); glBindTexture(GL_TEXTURE_2D,textures[1]);
        glTexSubImage2D(GL_TEXTURE_2D,0,0,0,w/2,h/2,GL_LUMINANCE_ALPHA,GL_UNSIGNED_BYTE,nv+ybytes);
        double uploaded=seconds();
        glDrawArrays(GL_TRIANGLE_STRIP,0,4); glFinish();
        double drawn=seconds();
        glReadPixels(0,0,ow,oh,GL_RGBA,GL_UNSIGNED_BYTE,rgba);
        double readback=seconds();
        require(glGetError()==GL_NO_ERROR,"upload/render/readback");
        double elapsed=seconds()-start;
        if (frame == 0 && dump) {
            FILE *file = fopen(dump, "wbx");
            require(file != NULL, "exclusive RGBA dump creation");
            require(fwrite(rgba, 1, rgba_bytes, file) == rgba_bytes, "RGBA dump write");
            require(fclose(file) == 0, "RGBA dump close");
        }
        if(frame<0 || !input){
            check_pixel(rgba,yvalue);check_pixel(rgba+rgba_bytes/2,yvalue);
            check_pixel(rgba+rgba_bytes-4,yvalue);
        }
        if(frame>=0){
            times[frame]=elapsed*1000;total+=elapsed;
            upload_total+=uploaded-start;draw_total+=drawn-uploaded;readback_total+=readback-drawn;
        }
    }
    double pipeline_seconds=seconds()-pipeline_start;
    qsort(times,frames,sizeof(double),compare);
    printf("{\"scope\":\"NV12 CPU upload, BT.709 shader, nearest resize, full RGBA readback; no decode/encode\",\"software_validation_only\":%s,\"shader_known_answers_passed\":true,\"stdin_nv12\":%s,\"frames\":%d,\"input\":[%d,%d],\"output\":[%d,%d],\"filter_stage_fps\":%.3f,\"wall_fps_including_stdin_wait\":%.3f,\"mean_stage_ms\":{\"upload_cpu_call\":%.3f,\"draw_finish\":%.3f,\"rgba_readback\":%.3f},\"frame_ms\":{\"p50\":%.3f,\"p95\":%.3f,\"p99\":%.3f,\"max\":%.3f}}\n",
        software?"true":"false",input?"true":"false",frames,w,h,ow,oh,frames/total,frames/pipeline_seconds,
        upload_total*1000/frames,draw_total*1000/frames,readback_total*1000/frames,
        times[(frames-1)*50/100],times[(frames-1)*95/100],times[(frames-1)*99/100],times[frames-1]);
    free(nv);free(rgba);glDeleteFramebuffers(1,&fbo);glDeleteTextures(3,textures);
    glDeleteBuffers(1,&vbo);glDeleteProgram(program);glDeleteShader(vertex);glDeleteShader(fragment);
    eglMakeCurrent(display,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);
    eglDestroyContext(display,context);eglTerminate(display);
    if(gbm)gbm_device_destroy(gbm);
    if(fd>=0)close(fd);
    return 0;
}
