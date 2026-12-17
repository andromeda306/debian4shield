/* Optional manual test: no KMS/master/display access, no clocks or rail writes.
 * Build against the isolated Mesa prefix; run under timeout after driver bring-up.
 * Default requires a GM20B/Nouveau renderer. --software-check tests this program
 * on a host/VM and explicitly does NOT prove hardware acceleration. */
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <gbm.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static void require(int condition, const char *message)
{
    if (!condition) {
        fprintf(stderr, "FAIL: %s (EGL 0x%x)\n", message, eglGetError());
        exit(1);
    }
}

int main(int argc, char **argv)
{
    int software = argc == 2 && !strcmp(argv[1], "--software-check");
    if (argc != 2 || (!software && strncmp(argv[1], "/dev/dri/renderD", 16))) {
        fprintf(stderr, "usage: %s /dev/dri/renderD128 | --software-check\n", argv[0]);
        return 64;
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
    printf("Renderer: %s\n", renderer);
    fflush(stdout);
    if (!software) {
        require(!strstr(renderer, "llvmpipe") && !strstr(renderer, "softpipe") &&
                !strstr(renderer, "lavapipe"), "refuse software rendering");
        require(strstr(renderer, "GM20B") || strstr(renderer, "NV12B") ||
                strstr(renderer, "gm20b"), "require Shield GM20B identity");
    }
    GLuint texture, framebuffer;
    glGenTextures(1, &texture);
    glBindTexture(GL_TEXTURE_2D, texture);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, 16, 16, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
    glGenFramebuffers(1, &framebuffer);
    glBindFramebuffer(GL_FRAMEBUFFER, framebuffer);
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, texture, 0);
    require(glCheckFramebufferStatus(GL_FRAMEBUFFER) == GL_FRAMEBUFFER_COMPLETE, "RGBA framebuffer");
    for (int iteration = 0; iteration < 32; iteration++) {
        const unsigned char expected[] = {iteration & 1 ? 255 : 0,
                                         iteration & 2 ? 255 : 0,
                                         iteration & 4 ? 255 : 0, 255};
        unsigned char pixels[16 * 16 * 4];
        glClearColor(expected[0] / 255.0f, expected[1] / 255.0f, expected[2] / 255.0f, 1);
        glClear(GL_COLOR_BUFFER_BIT);
        glFinish();
        glReadPixels(0, 0, 16, 16, GL_RGBA, GL_UNSIGNED_BYTE, pixels);
        require(glGetError() == GL_NO_ERROR, "clear/readback GL error");
        for (size_t pixel = 0; pixel < sizeof(pixels); pixel += 4)
            require(!memcmp(pixels + pixel, expected, 4), "known-answer pixel mismatch");
    }
    glDeleteFramebuffers(1, &framebuffer);
    glDeleteTextures(1, &texture);
    eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
    eglDestroyContext(display, context);
    eglTerminate(display);
    if (gbm) gbm_device_destroy(gbm);
    if (fd >= 0) close(fd);
    puts(software ? "PASS: software harness only; hardware NOT verified" :
                    "PASS: GM20B clear/readback only; shader/compute/video/soak NOT verified");
    return 0;
}
