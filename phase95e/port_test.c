// Standalone assertions run only in the temporary fixture built by port.py.
#include <assert.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

struct plugin_job;
struct plugin_job *red_job_start(const char *, const char *, const char *, size_t);
int red_job_next(struct plugin_job *, unsigned char *, size_t);
void red_job_close(struct plugin_job *);
void red_job_kill(struct plugin_job *);
struct plugin_scan;
struct plugin_scan *red_scan_open(const char *, const char *, int);
int red_scan_next(struct plugin_scan *, unsigned char *, size_t);
int red_scan_read(struct plugin_scan *, unsigned char *, size_t);
void red_scan_close(struct plugin_scan *);

static unsigned char out[262145];

static int poll_job(struct plugin_job *job) {
    for (int n = 0; n < 3000; n++) {
        int rc = red_job_next(job, out, sizeof out);
        if (rc) return rc;
        usleep(1000);
    }
    abort();
}

static void jobs(const char *root, const char *tool) {
    assert(!red_job_start("relative",root,NULL,0));
    assert(!red_job_start(tool,root,"no NUL",6));
    char too_many[65] = {0};
    assert(!red_job_start(tool,root,too_many,sizeof too_many));
    const char args[] = "lines\0\0$NAME\0with spaces\0a;b";
    struct plugin_job *job = red_job_start(tool,root,args,sizeof args);
    assert(job);
    int a=0,b=0;
    for (;;) {
        int rc = poll_job(job);
        if (rc == -3) { assert(out[0]==7); break; }
        assert(rc>=1);
        if (out[0]==1) {
            const char *expected[] = {"first", "", "雪", "tail"};
            assert(a<4 && (size_t)(rc-1)==strlen(expected[a]));
            assert(!memcmp(out+1,expected[a],(size_t)(rc-1)));
            a++;
        } else {
            assert(out[0]==2 && rc==8 && !memcmp(out+1,"warning",7));
            b++;
        }
    }
    assert(a==4 && b==1);
    red_job_close(job);
    job=red_job_start(tool,root,"overflow",9);
    assert(job && poll_job(job)==-2);
    assert(poll_job(job)==3 && out[0]==1 && !memcmp(out+1,"ok",2));
    assert(poll_job(job)==-3 && !out[0]);
    red_job_close(job);
    job=red_job_start(tool,root,"limit",6);
    assert(job && poll_job(job)==-2);
    assert(poll_job(job)==-5);
    red_job_close(job);
    job=red_job_start(tool,root,"wait",5);
    assert(job && poll_job(job)==6 && !memcmp(out+1,"ready",5));
    red_job_kill(job);
    red_job_kill(job);
    assert(poll_job(job)==-4);
    red_job_close(job);
    for (int i=0; i<12; i++) {
        job=red_job_start(tool,root,"wait",5);
        assert(job);
        red_job_close(job);
    }
    assert(waitpid(-1,NULL,WNOHANG)==-1);
    puts("Exact argv, private environment, both streams, overflow recovery, kill and reaping passed");
}

static void scans(const char *root) {
    const char *bad[] = {"", "..", "/tmp", "src/..", "src//dir", "alias", ".hidden", "ignored"};
    for (size_t i=0; i<sizeof bad/sizeof *bad; i++) assert(!red_scan_open(root,bad[i],0));
    struct plugin_scan *s=red_scan_open(root,"missing",0);
    assert(s && red_scan_next(s,out,4096)==-4);
    red_scan_close(s);
    s=red_scan_open(root,"src/dir/item",0);
    assert(s && red_scan_next(s,out,4096)==-3);
    red_scan_close(s);
    assert(!red_scan_open(root,"src/dir/item/child",0));
    s=red_scan_open(root,".",1);
    assert(s);
    int files=0,dirs=0;
    for (;;) {
        int n=red_scan_next(s,out,4096);
        if (n==-2) continue;
        if (!n) break;
        assert(n>1);
        if (out[0]==1) {
            assert(n==13 && !memcmp(out+1,"src/dir/item",12));
            assert(red_scan_read(s,out,32)==4 && !memcmp(out,"safe",4));
            assert(red_scan_read(s,out,32)<0);
            files++;
        } else { assert(out[0]==2); dirs++; }
    }
    assert(files==1 && dirs==2);
    red_scan_close(s);
    s=red_scan_open(root,"src/dir",0);
    assert(s && red_scan_next(s,out,4096)==5);
    assert(!rename("src/dir","moved"));
    assert(!symlink("../.hidden","src/dir"));
    assert(red_scan_read(s,out,32)==4 && !memcmp(out,"safe",4));
    red_scan_close(s);
    s=red_scan_open(root,"moved",0);
    assert(s && red_scan_next(s,out,4096)==5);
    assert(!rename("moved/item","moved/saved"));
    assert(!symlink("../.hidden/item","moved/item"));
    assert(red_scan_read(s,out,32)<0);
    red_scan_close(s);
    puts("Ignored paths, links, FIFO, parent replacement and leaf replacement passed");
}

int main(int argc,char **argv) {
    assert(argc==3);
    jobs(argv[1],argv[2]);
    scans(argv[1]);
}
