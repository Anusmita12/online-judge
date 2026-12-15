/*
 * The supervisor that lives inside every sandbox container.
 *
 *   runner hold SECONDS                 PID 1: keeps the container alive, then exits so that
 *                                       a container whose worker died cleans itself up.
 *   runner run CPU_MS WALL_MS CMD...    Runs one program and measures it.
 *
 * "run" passes stdin and stdout straight through to the program. On its own stderr it
 * writes one report line, followed by what the program wrote to stderr:
 *
 *   <exited|signaled|timeout> <code> <cpu_ms> <wall_ms> <max_rss_kb> <oom_killed>
 *
 * The program never holds the file descriptor the report goes to, so it can't forge one.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define CPU_STAT "/sys/fs/cgroup/cpu.stat"
#define MEMORY_EVENTS "/sys/fs/cgroup/memory.events"
#define STDERR_KEEP (64 * 1024)
#define POLL_MS 5

static void die(const char *what) {
    fprintf(stderr, "broken %s: %s\n", what, strerror(errno));
    exit(125);
}

static long long now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000LL + t.tv_nsec / 1000000;
}

static int open_counter(const char *path) {
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) die(path);
    return fd;
}

/* Reads "key number" from a cgroup file. These count the whole container, so a program
 * can't hide CPU time or memory use in child processes.
 *
 * The file stays open between reads. Opening it needs a little kernel memory, and when a
 * fork bomb has used up the container's memory, the supervisor would get stuck waiting for
 * some, just when it has to act. */
static long long read_counter(int fd, const char *key) {
    char text[4096];
    ssize_t size = pread(fd, text, sizeof text - 1, 0);
    if (size <= 0) die(key);
    text[size] = '\0';
    size_t length = strlen(key);
    for (char *line = text; line; line = strchr(line, '\n')) {
        if (*line == '\n') line++;
        if (strncmp(line, key, length) == 0 && line[length] == ' ')
            return atoll(line + length + 1);
    }
    errno = ENOENT;
    die(key);
    return 0;
}

static int hold(long long seconds) {
    long long deadline = now_ms() + seconds * 1000;
    sigset_t child;
    struct timespec second = {1, 0};
    sigemptyset(&child);
    sigaddset(&child, SIGCHLD);
    sigprocmask(SIG_BLOCK, &child, NULL);
    /* PID 1 inherits orphaned processes and must reap them, or they pile up as zombies. */
    while (now_ms() < deadline) {
        sigtimedwait(&child, NULL, &second);
        while (waitpid(-1, NULL, WNOHANG) > 0) {
        }
    }
    return 0;
}

static char kept[STDERR_KEEP];
static size_t kept_size = 0;

/* Reads what is available. Returns 0 once the pipe is closed. The program can always
 * write more; everything past STDERR_KEEP is thrown away. */
static int drain(int fd) {
    char chunk[4096];
    for (;;) {
        ssize_t n = read(fd, chunk, sizeof chunk);
        if (n == 0) return 0;
        if (n < 0) return errno == EAGAIN || errno == EINTR;
        size_t room = STDERR_KEEP - kept_size;
        size_t take = (size_t)n < room ? (size_t)n : room;
        memcpy(kept + kept_size, chunk, take);
        kept_size += take;
    }
}

static int run(long long cpu_limit_ms, long long wall_limit_ms, char **command) {
    int err[2], gate[2], status = 0, timed_out = 0;
    struct rusage usage;

    /* CLOEXEC: closed automatically in the user's program. */
    int report = fcntl(STDERR_FILENO, F_DUPFD_CLOEXEC, 10);
    if (report < 0 || pipe2(err, O_CLOEXEC) || pipe2(gate, O_CLOEXEC)) die("setup");

    int memory_events = open_counter(MEMORY_EVENTS);
    int cpu_stat = open_counter(CPU_STAT);
    long long oom_before = read_counter(memory_events, "oom_kill");
    long long cpu_before = read_counter(cpu_stat, "usage_usec");
    long long start = now_ms();

    pid_t pid = fork();
    if (pid < 0) die("fork");
    if (pid == 0) {
        char go;
        /* If memory runs out, the kernel should kill this process, not the supervisor. */
        int adj = open("/proc/self/oom_score_adj", O_WRONLY | O_CLOEXEC);
        if (adj < 0 || write(adj, "1000", 4) != 4) die("oom_score_adj");
        close(gate[1]);
        if (read(gate[0], &go, 1) != 0) _exit(125); /* wait until the parent is protected */
        dup2(err[1], STDERR_FILENO);
        execvp(command[0], command);
        _exit(127);
    }
    /* Both processes have the same user. This stops the program from attaching to the
     * supervisor, or opening its files through /proc. */
    if (prctl(PR_SET_DUMPABLE, 0)) die("prctl");
    /* Keep the supervisor in RAM, so it stays responsive when the program has used up the
     * container's memory. The program doesn't inherit this. */
    if (mlockall(MCL_CURRENT)) die("mlockall");
    close(err[1]);
    close(gate[0]);
    close(gate[1]);
    fcntl(err[0], F_SETFL, O_NONBLOCK);

    struct pollfd stderr_pipe = {err[0], POLLIN, 0};
    for (;;) {
        if (poll(&stderr_pipe, 1, POLL_MS) > 0 && !drain(err[0])) stderr_pipe.fd = -1;
        if (wait4(pid, &status, WNOHANG, &usage) == pid) break;
        long long cpu = (read_counter(cpu_stat, "usage_usec") - cpu_before) / 1000;
        if (cpu > cpu_limit_ms || now_ms() - start > wall_limit_ms) {
            timed_out = 1;
            /* Everything at once (see below). Killing only the main process would leave a
             * fork bomb's children competing for memory, and it could take minutes to exit. */
            kill(-1, SIGKILL);
            wait4(pid, &status, 0, &usage);
            break;
        }
    }
    long long wall = now_ms() - start;
    long long cpu = (read_counter(cpu_stat, "usage_usec") - cpu_before) / 1000;
    /* Kill everything the program left running, so nothing survives into the next test.
     * -1 means every process in the container except this one and PID 1. */
    kill(-1, SIGKILL);
    drain(err[0]);

    int oom = read_counter(memory_events, "oom_kill") > oom_before;
    const char *kind = timed_out ? "timeout" : WIFSIGNALED(status) ? "signaled" : "exited";
    int code = WIFSIGNALED(status) ? WTERMSIG(status) : WEXITSTATUS(status);
    dprintf(report, "%s %d %lld %lld %ld %d\n", kind, code, cpu, wall, usage.ru_maxrss, oom);
    for (size_t sent = 0; sent < kept_size;) {
        ssize_t n = write(report, kept + sent, kept_size - sent);
        if (n <= 0) break;
        sent += (size_t)n;
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 3 && strcmp(argv[1], "hold") == 0) {
        prctl(PR_SET_DUMPABLE, 0);
        return hold(atoll(argv[2]));
    }
    if (argc >= 5 && strcmp(argv[1], "run") == 0)
        return run(atoll(argv[2]), atoll(argv[3]), argv + 4);
    fprintf(stderr, "usage: runner hold SECONDS | runner run CPU_MS WALL_MS CMD...\n");
    return 2;
}
