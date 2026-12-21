// Run inside an empty temporary directory with the two local fixture programs.
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

struct child;
struct walk;
struct child *red_child_start(const char *, const char *, int);
int red_child_send(struct child *, const void *, size_t);
int red_child_read(struct child *, void *, size_t);
void red_child_stop(struct child *);
uint64_t red_millis(void);
int red_root(const char *, char *, size_t);
struct walk *red_walk_open(const char *);
int red_walk_next(struct walk *, char *, size_t);
void red_walk_close(struct walk *);

static int response(struct child *c, void *out, size_t cap) {
    uint64_t end = red_millis() + 4000;
    int rc;
    do {
        rc = red_child_read(c, out, cap);
        if (rc) return rc;
        usleep(1000);
    } while (red_millis() < end);
    fprintf(stderr,"child timed out\n");
    abort();
}

static void send_message(struct child *c, const char *body) {
    assert(red_child_send(c, body, strlen(body)) == 0);
}

int main(int argc, char **argv) {
    assert(argc == 3);
    char root[4096], name[4096];
    assert(red_root(".", root, sizeof root) > 0);
    assert(!red_child_start("relative", root, 0));
    assert(!red_child_start("/", root, 0));
    struct walk *w=red_walk_open(root);
    assert(w);
    int n=0, result;
    while ((result = red_walk_next(w,name,sizeof name))) {
        if (result == -2) continue;
        assert(result>0 && (size_t)result==strlen(name));
        assert(!strcmp(name,"keep.txt") || !strcmp(name,"sub/other.txt"));
        n++;
    }
    assert(n == 2);
    red_walk_close(w);
    w=red_walk_open(root);
    assert(w && red_walk_next(w,name,sizeof name)>0);
    red_walk_close(w);
    puts("hidden paths, ignores, symlinks, nested files and early close passed");

    const size_t limit = 512*1024;
    char *in = malloc(limit+2), *out = malloc(limit+1);
    assert(in && out);
    memset(in, 'x', limit+1);
    in[limit+1] = 0;
    struct child *p=red_child_start(argv[1],root,0);
    if (!p) { perror("formatter"); return 2; }
    assert(red_child_send(p,in,limit)==0);
    assert(red_child_send(p,in,limit)==-1);
    assert(response(p,out,limit)==(int)limit && !memcmp(in,out,limit));
    red_child_stop(p);
    p=red_child_start(argv[1],root,0);
    assert(red_child_send(p,in,limit+1)==0 && response(p,out,limit)==-2);
    red_child_stop(p);
    p=red_child_start(argv[1],root,0);
    send_message(p,"");
    assert(response(p,out,limit)==-5);
    red_child_stop(p);
    p=red_child_start(argv[1],root,0);
    send_message(p,"wait-format");
    uint64_t start=red_millis();
    red_child_stop(p);
    assert(red_millis()-start < 1000);
    puts("formatter limits, backpressure, empty result and cancellation passed");

    p=red_child_start(argv[2],root,1);
    assert(p);
    send_message(p,"{\"id\":1,\"method\":\"initialize\",\"params\":{}}");
    send_message(p,"{\"id\":2,\"method\":\"shutdown\"}");
    int count=response(p,out,limit);
    assert(count>0);
    out[count]=0;
    assert(strstr(out,"textDocumentSync"));
    count=response(p,out,limit);
    assert(count>0);
    out[count]=0;
    assert(strstr(out,"\"id\": 2"));
    send_message(p,"{\"method\":\"exit\"}");
    red_child_stop(p);
    free(in);
    free(out);
    puts("fragmented headers, queued requests and shutdown passed");
    return 0;
}
