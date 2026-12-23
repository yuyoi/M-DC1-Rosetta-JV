"""A pretend sound chip that remembers what is written to it, so Roland's code can read it back."""
import h8emu
def fit(e):
    e.c1=[[0]*8 for _ in range(32)]; e.c2=[[0]*16 for _ in range(32)]; e.csel=e.wl=e.rl=0; e.cmask=e.cpend=0; e.cupd=0; e.clog=[]; e.cnt=0
    bw=h8emu.H8.wr8; br=h8emu.H8.sound_r
    def wr(s,a,v):
        bw(s,a,v)
        if a>>16!=0xA0: return
        o=a&0x3F; v&=255; s.clog.append((s.cycles,'W',o,v,s.sr>>8&7,s.cp,s.pc))
        if o<4: sh=24-8*o; s.cpend=s.cpend&~(255<<sh)|v<<sh; s.cupd=1
        elif o==0x3E: s.csel=v&31
        elif 4<=o<0x10 or 0x24<=o<0x30:
            k=o&3
            if k==1: s.wl=s.wl&~0xF0000|(v&15)<<16
            elif k==2: s.wl=s.wl&~0xFF00|v<<8
            elif k==3: s.wl=s.wl&~255|v; s.c1[s.csel][(1 if o&32 else 0)|(0 if o&8 else 4)|(0 if o&4 else 2)]=s.wl
        elif 0x10<=o<0x20 or 0x30<=o<0x38:
            if o&1: s.wl=s.wl&~255|v; s.c2[s.csel][(o>>1&7)|(8 if o&32 else 0)]=s.wl&0xFFFF
            else: s.wl=s.wl&~0xFF00|v<<8
    def rd(s,o):
        o&=0x3F
        if s.csel==30 and o==0x34: s.c2[30][10]=(lambda x:(x>>1)|(((x^x>>1^x>>7^x>>12)&1)<<15))(s.c2[30][10] or 1)
        s.clog.append((s.cycles,'R',o,0,s.sr>>8&7,s.cp,s.pc))
        if o<4: s.cmask=s.cpend if s.cupd else s.cmask; s.cupd=0; return 0
        if o in(0x3C,0x3E): return s.cupd*32
        if o==0x3F: return br(s,o)
        if 4<=o<0x10 or 0x24<=o<0x30:
            if o&3==1: s.rl=s.c1[s.csel][(1 if o&32 else 0)|(0 if o&8 else 4)|(0 if o&4 else 2)]
        elif 0x10<=o<0x20 or 0x30<=o<0x38:
            if not o&1: s.rl=s.c2[s.csel][(o>>1&7)|(8 if o&32 else 0)]
        elif 0x39<=o<=0x3B: return s.rl>>(16,8,0)[o-0x39]&(15 if o==0x39 else 255)
        return 0
    h8emu.H8.wr8=wr; h8emu.H8.sound_r=rd
