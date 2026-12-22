// Run in an empty disposable directory only.
#include <assert.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/file.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef __APPLE__
#include <sys/xattr.h>
#endif

int red_path(const char *, char *, size_t);
int red_load(const char *, unsigned char *, size_t);
int red_load_config(const char *, unsigned char *, size_t);
int red_store(const char *, const unsigned char *, size_t, const unsigned char *, size_t, int);

static const unsigned char text[] = "first\r\n";
static const unsigned char next[] = "next";
static void unchanged(const char *path, const unsigned char *expected, size_t length) {
    unsigned char actual[128] = {0};
    assert(red_load(path, actual, sizeof actual) == (int)length);
    assert(!memcmp(actual, expected, length));
}

int main(void) {
    char path[4096];
    unsigned char byte[1];
    int n = red_path("./fixture", path, sizeof path);
    assert(n > 0 && strlen(path) == (size_t)n && path[0] == '/');
    assert(red_path("./fixture", path, 2) == -3);
    assert(red_path("./fixture", path, sizeof path) == n);
    assert(red_load(path, byte, 1) == -2);
    assert(red_store(path, text, 7, NULL, 0, 0) == 0);
    assert(red_load(path, byte, 1) == -3);
    assert(red_store(path, next, 4, NULL, 0, 0) == -9);
    assert(red_store(path, next, 4, next, 4, 1) == -8);
    assert(red_store(path, next, 4, text, 6, 1) == -8);
    unchanged(path, text, 7);
    assert(!chmod(path,0400));
    assert(red_store(path, next, 4, text, 7, 1) == -7);
    assert(!chmod(path,0640));
    assert(!symlink(path,"alias"));
    unsigned char config[7];
    assert(red_load_config("alias",config,sizeof config) == 7);
    assert(!memcmp(config,text,sizeof config));
    assert(red_load_config("alias",byte,1) == -3);
    assert(red_load("alias",byte,1) == -5);
    assert(red_store("alias",next,4,NULL,0,2) == -5);
    assert(!link(path,"hard-link"));
    assert(red_store(path,next,4,NULL,0,2) == -5);
    assert(!unlink("hard-link"));
    assert(!mkfifo("pipe",0600));
    assert(!symlink("pipe","pipe-link"));
    assert(red_load_config("pipe-link",byte,1) == -4);
    assert(red_load("pipe",byte,1) == -4);
    assert(red_store("pipe",next,4,NULL,0,2) == -4);
    int fd = open(path,O_RDONLY);
    assert(fd >= 0 && !flock(fd,LOCK_EX|LOCK_NB));
    assert(red_store(path,next,4,text,7,1) == -6);
    assert(!close(fd));
    unchanged(path,text,7);
    puts("Creation, byte comparison, size, permissions, links, special files and locks passed");

    // A failed staging write must leave the old file intact.
    struct rlimit previous;
    assert(!getrlimit(RLIMIT_FSIZE, &previous));
    struct rlimit short_write = { 2, previous.rlim_max };
    assert(signal(SIGXFSZ,SIG_IGN) != SIG_ERR);
    assert(!setrlimit(RLIMIT_FSIZE,&short_write));
    assert(red_store(path,next,4,text,7,1) < 0);
    assert(!setrlimit(RLIMIT_FSIZE,&previous));
    unchanged(path,text,7);
    puts("Injected short write preserved the old bytes");
#ifdef __APPLE__
    assert(!setxattr(path,"pilot.test","abc",3,0,0));
#endif
    assert(red_store(path,next,4,text,7,1) == 0);
    unchanged(path,next,4);
    struct stat saved;
    assert(!stat(path,&saved) && (saved.st_mode & 0777) == 0640);
#ifdef __APPLE__
    char value[3];
    assert(getxattr(path,"pilot.test",value,3,0,0) == 3 && !memcmp(value,"abc",3));
#endif
    assert(red_store(path,NULL,0,NULL,0,2) == 0);
    assert(red_load(path,byte,1) == 0);
    assert(red_store(path,text,7,NULL,0,1)==0);
    assert(!unlink(path));
    assert(red_store(path,next,4,text,7,1) == -8);
    assert(access(path,F_OK) != 0);
    puts("Replacement, metadata, empty content and deleted-file conflict passed");
    return 0;
}
