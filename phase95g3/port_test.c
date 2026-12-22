// Called only from the temporary workspace in port.py.
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

int red_restore_read(const char *, const char *, const char *, const char *,
                     unsigned char *, size_t);

int main(int argc, char **argv) {
    assert(argc == 3);
    const char *root = argv[1];
    unsigned char data[16];
    memset(data, 0, sizeof data);
    assert(red_restore_read(root, "good", "", "", data, 3) == -3);
    assert(red_restore_read(root, "good", "", "", data, 4) == 4);
    assert(!memcmp(data, "text", 4) && data[4] == 0);
    assert(red_restore_read(root, "empty", "", "", data, 0) == 0);
    assert(red_restore_read(root, "missing", "", "", data, sizeof data) == -2);
    assert(red_restore_read(argv[2], "other", "", "", data, sizeof data) < 0);
    assert(red_restore_read(root, "preferences", "settings-link", "", data, sizeof data) < 0);
    assert(red_restore_read(root, "protected", "", "protected", data, sizeof data) < 0);
    const char *denied[] = {
        "pipe", "alias", "hard", "clone", "skip", "id_rsa", ".env",
        "keys.pem", "hidden", "x.secret", "unreadable", "binary", "sub",
        "sub/other", "../good", "/good", "bad\\name", "", NULL
    };
    for (int i = 0; denied[i]; i++) {
        assert(red_restore_read(root, denied[i], "", "", data, sizeof data) < 0);
    }
    for (int i = 0; i < 1024; i++) {
        assert(red_restore_read(root, "alias", "", "", data, sizeof data) < 0);
        assert(red_restore_read(root, "good", "", "", data, sizeof data) == 4);
    }
    puts("Direct children, descriptor reuse, bounds, protected paths, links and ignores passed");
    return 0;
}
