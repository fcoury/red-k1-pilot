// Called only from the temporary workspace in port.py.
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

int red_restore_read(const char *, const char *, const char *, const char *,
                     unsigned char *, size_t, const uint64_t *, const uint64_t *);
int red_load_private_tracked(const char *, unsigned char *, size_t, uint64_t *);
int red_load_config_tracked(const char *, unsigned char *, size_t, uint64_t *);

int main(int argc, char **argv) {
    assert(argc == 3);
    const char *root = argv[1];
    uint64_t config[2] = {0}, state[2] = {0};
    unsigned char data[16];
    memset(data, 0, sizeof data);
    assert(red_restore_read(root, "good", "", "", data, 3, config, state) == -3);
    assert(red_restore_read(root, "good", "", "", data, 4, config, state) == 4);
    assert(!memcmp(data, "text", 4) && data[4] == 0);
    assert(red_restore_read(root, "empty", "", "", data, 0, config, state) == 0);
    assert(red_restore_read(root, "missing", "", "", data, sizeof data, config, state) == -2);
    assert(red_restore_read(argv[2], "other", "", "", data, sizeof data, config, state) < 0);
    assert(red_restore_read(root, "preferences", "settings-link", "", data, sizeof data, config, state) < 0);
    assert(red_restore_read(root, "protected", "", "protected", data, sizeof data, config, state) < 0);
    const char *denied[] = {
        "pipe", "alias", "hard", "clone", "skip", "id_rsa", ".env",
        "keys.pem", "hidden", "x.secret", "unreadable", "binary", "sub",
        "sub/other", "../good", "/good", "bad\\name", "", NULL
    };
    for (int i = 0; denied[i]; i++) {
        assert(red_restore_read(root, denied[i], "", "", data, sizeof data, config, state) < 0);
    }
    for (int i = 0; i < 1024; i++) {
        assert(red_restore_read(root, "alias", "", "", data, sizeof data, config, state) < 0);
        assert(red_restore_read(root, "good", "", "", data, sizeof data, config, state) == 4);
    }
    assert(red_load_private_tracked("protected", data, sizeof data, state) == 4);
    assert(red_load_config_tracked("settings-link", data, sizeof data, config) == 4);
    assert(state[1] && config[1] && state[1] != config[1]);
    assert(!rename("protected", "moved"));
    assert(!rename("preferences", "saved"));
    assert(red_restore_read(root, "moved", "", "protected", data, 16, config, state) < 0);
    assert(red_restore_read(root, "saved", "settings-link", "", data, 16, config, state) < 0);
    assert(red_restore_read(root, "good", "", "", data, 16, config, state) == 4);
    puts("Direct children, descriptor reuse, bounds, protected paths, links and ignores passed");
    return 0;
}
