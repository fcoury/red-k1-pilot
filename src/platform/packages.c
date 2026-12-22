// Resolve the explicitly selected root once. Walk each source path relative
// to that descriptor so intermediate links cannot redirect module loads.
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define DIRECTORY_FLAGS (O_DIRECTORY | O_NOFOLLOW | O_RDONLY | O_CLOEXEC)
enum { MAX_PACKAGES = 16, MAX_ENTRIES = 4096 };

struct package_dir { int fd; };
int red_load_leaf(int, const char *, unsigned char *, size_t);

static int directory(const char *root) {
    if (!root || !*root || strlen(root) >= PATH_MAX) return -1;
    char path[PATH_MAX];
    strcpy(path, root);
    size_t n = strlen(path);
    while (n > 1 && path[n-1] == '/') path[--n] = 0;
    return open(path, DIRECTORY_FLAGS);
}

struct package_dir *red_package_open(const char *root) {
    int fd = directory(root);
    if (fd < 0) return NULL;
    struct package_dir *dir = malloc(sizeof *dir);
    if (!dir) { close(fd); return NULL; }
    dir->fd = fd;
    return dir;
}

void red_package_close(struct package_dir *dir) {
    if (!dir) return;
    close(dir->fd);
    free(dir);
}

int red_package_read(struct package_dir *dir, const char *path, unsigned char *out, size_t cap) {
    if (!dir || !path || !out || strlen(path) >= PATH_MAX) return -1;
    char copy[PATH_MAX];
    strcpy(copy, path);
    char *next = copy;
    int parent = dir->fd;
    int result = -1;
    while (next) {
        char *part = strsep(&next, "/");
        if (!*part || !strcmp(part, ".") || !strcmp(part, "..")) break;
        if (!next) {
            result = red_load_leaf(parent, part, out, cap);
            break;
        }
        int child = openat(parent, part, DIRECTORY_FLAGS);
        if (child < 0) break;
        if (parent != dir->fd) close(parent);
        parent = child;
    }
    if (parent != dir->fd) close(parent);
    return result;
}

static int compare(const void *a, const void *b) {
    return strcmp(a, b);
}

int red_package_discover(const char *root, char *out, size_t capacity) {
    if (!out) return -1;
    int fd = directory(root);
    if (fd < 0) return -1;
    DIR *dir = fdopendir(fd);
    if (!dir) { close(fd); return -1; }
    char names[MAX_PACKAGES][NAME_MAX + 1];
    size_t count = 0, visits = 0;
    int result = -1;
    for (;;) {
        errno = 0;
        struct dirent *entry = readdir(dir);
        if (!entry) { if (errno) goto done; break; }
        if (++visits > MAX_ENTRIES) goto done;
        const char *name = entry->d_name;
        if (*name == '.' || strpbrk(name, "\r\n") || strlen(name) > NAME_MAX) continue;
        int child = openat(fd, name, DIRECTORY_FLAGS);
        if (child < 0) continue;
        struct stat st;
        int ok = fstatat(child, "red-plugin.toml", &st, AT_SYMLINK_NOFOLLOW) == 0 &&
                 S_ISREG(st.st_mode);
        close(child);
        if (!ok) continue;
        if (count == MAX_PACKAGES) goto done;
        strcpy(names[count++], name);
    }
    qsort(names, count, sizeof names[0], compare);
    size_t used = 0;
    for (size_t i = 0; i < count; i++) {
        size_t n = strlen(names[i]);
        if (n + (i != 0) > capacity - used) goto done;
        if (i != 0) out[used++] = '\n';
        memcpy(out + used, names[i], n);
        used += n;
    }
    result = (int)used;
done:
    closedir(dir);
    return result;
}
