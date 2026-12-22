// Use only in the disposable directory assembled by port.py.
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

struct child;
struct child *red_provider_start(const char *);
void red_child_stop(struct child *);
int red_child_read(struct child *, unsigned char *, size_t);
int red_child_send(struct child *,const unsigned char *,size_t);
int red_agent_file(const char *,const char *);
int red_agent_writable(const char *,const char *);

int main(int argc,char **argv) {
    assert(argc==3);
    const char *root=argv[1];
    assert(red_agent_file(root,"doc.md"));
    assert(red_agent_file(root,"RED.toml"));
    assert(!red_agent_writable(root,"RED.toml"));
    assert(red_agent_writable(root,"doc.md"));
    assert(!chmod("doc.md",0444));
    assert(red_agent_file(root,"doc.md") && !red_agent_writable(root,"doc.md"));
    assert(!chmod("doc.md",0600));
    const char *bad[]={"../doc.md","sub/doc.md","sub","/doc.md","","doc.link","clone","dup",
        "pipe","id_ed25519","id_rsa",".env","a.KEY","cert.PEM","a.secret","MyCredentials",
        "skip.txt","hidden.md","temporary.log","child.csv","other.yaml","config.pfx","config.p12",".config","gone"};
    for(size_t i=0;i<sizeof bad/sizeof *bad;i++) assert(!red_agent_file(root,bad[i]));
    assert(!rename("doc.md","away"));
    assert(!symlink("away","doc.md"));
    assert(!red_agent_file(root,"doc.md"));
    assert(!red_provider_start("relative"));
    for(int i=0;i<8;i++) {
        struct child *p=red_provider_start(argv[2]);
        assert(p);
        assert(!red_child_send(p,(const unsigned char *)"hello",5));
        int n=0;
        unsigned char buf[128];
        for(int t=0;t<5000 && !n;t++) {
            n=red_child_read(p,buf,sizeof buf);
            if (!n) usleep(1000);
        }
        assert(n==5 && !memcmp(buf,"clean",5));
        red_child_stop(p);
    }
    assert(waitpid(-1,NULL,WNOHANG)==-1);
    puts("Provider isolation, frame transfer, reaping, regular file, ignored and sensitive paths passed");
}
