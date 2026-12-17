/* Execute one daemon with THP disabled, preserving PID, sockets and environment.
 * Failure to apply this optional optimization must not prevent logging.
 */
#include <stdio.h>
#include <sys/prctl.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    if (argc < 2) {
        fputs("Usage: shield-without-thp /absolute/program [arguments...]\n", stderr);
        return 64;
    }
    if (prctl(PR_SET_THP_DISABLE, 1L, 0L, 0L, 0L) < 0)
        perror("shield-without-thp: optional THP setting unavailable");
    execv(argv[1], argv + 1);
    perror("shield-without-thp: exec");
    return 127;
}
