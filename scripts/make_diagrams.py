#!/usr/bin/env python3
"""Generate muted architecture/concept diagrams (Pillow, no other deps)."""
from PIL import Image, ImageDraw, ImageFont

NAVY=(35,64,94); TEAL=(46,125,123); AMBER=(196,123,42); RED=(176,74,74)
GREEN=(47,125,79); INK=(29,42,56); MUTED=(91,107,122); BG=(238,242,245)
CARD=(255,255,255); LINE=(190,205,218)
F="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FB="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def font(size,bold=False): return ImageFont.truetype(FB if bold else F,size)
def box(d,xy,fill=CARD,outline=LINE,r=16,width=2):
    d.rounded_rectangle(xy,radius=r,fill=fill,outline=outline,width=width)
def text(d,xy,s,size=24,color=INK,bold=False,anchor="la"):
    d.multiline_text(xy,s,font=font(size,bold),fill=color,anchor=anchor,spacing=6)
def arrow(d,x1,y1,x2,y2,color=NAVY):
    d.line([x1,y1,x2,y2],fill=color,width=4)
    d.polygon([(x2,y2),(x2-14,y2-8),(x2-14,y2+8)],fill=color)

def concept():
    im=Image.new("RGB",(1600,900),BG); d=ImageDraw.Draw(im)
    text(d,(60,45),"My AI had 100 tools. It couldn't pick the right one.",40,NAVY,True)
    text(d,(60,105),"Binding every schema vs routing to the few that matter",26,MUTED)
    # left: all tools
    box(d,(60,180,740,800),CARD,RED,20,3)
    text(d,(100,215),"✗  Bind all 100 tools",32,RED,True)
    for i in range(100):
        x=100+(i%10)*60; y=290+(i//10)*38
        d.rounded_rectangle((x,y,x+48,y+26),radius=6,fill=(240,225,225),outline=(210,170,170))
    text(d,(100,700),"8,520 schema tokens every request\nnear-sibling tools confuse the pick",25,INK)
    # right: routed
    box(d,(860,180,1540,800),CARD,TEAL,20,3)
    text(d,(900,215),"✓  Route, then bind 5",32,GREEN,True)
    labels=["payments_refund_payment","payments_void_payment","payments_dispute_charge",
            "payments_charge_card","support_create_ticket"]
    for i,lab in enumerate(labels):
        y=290+i*72
        fill=NAVY if i==0 else (220,235,232)
        box(d,(900,y,1500,y+56),fill,TEAL,12,2)
        text(d,(925,y+14),("★ " if i==0 else "")+lab,24,(255,255,255) if i==0 else INK,i==0)
    text(d,(900,680),"~450 schema tokens · gold tool in set\nambiguous? expand to 10, don't guess",25,INK)
    im.save("assets/concept.png")

def architecture():
    im=Image.new("RGB",(1600,900),BG); d=ImageDraw.Draw(im)
    text(d,(60,45),"Architecture — deterministic routing, model only picks",40,NAVY,True)
    steps=[("MCP servers","tools/list\n100 tools\n10 domains"),
           ("Registry","schema index\nnames · tags · args"),
           ("Retrieval","lexical TF-IDF +\nlive embeddings"),
           ("Hybrid fusion","RRF top-5\nambiguous → top-10"),
           ("Binding","bound schemas only\nreach the model"),
           ("Live model","picks 1 bound tool\nargs validated")]
    x=45
    for i,(title,sub) in enumerate(steps):
        box(d,(x,300,x+225,560),CARD,TEAL if i in (2,3,4) else NAVY,18,3)
        for j,line in enumerate([title]+sub.split("\n")):
            f=font(24,True) if j==0 else font(20)
            w=d.textlength(line,font=f)
            d.text((x+112-w/2,350 if j==0 else 425+(j-1)*34),line,font=f,
                   fill=NAVY if j==0 else MUTED)
        if i<5: arrow(d,x+228,430,x+258,430)
        x+=258
    box(d,(45,640,760,800),(246,249,251),LINE,16,2)
    text(d,(75,670),"Guardrails",28,NAVY,True)
    text(d,(75,715),"scope lock · injection screen · invented tools rejected\nunknown / invalid arguments rejected before dispatch",23,INK)
    box(d,(840,640,1555,800),(246,249,251),LINE,16,2)
    text(d,(870,670),"Caching",28,NAVY,True)
    text(d,(870,715),"tool embeddings indexed once · query embeddings cached\nroute cache: repeat requests return in microseconds",23,INK)
    text(d,(60,190),"Request: “Refund $49 to customer C-102 for the duplicate charge”",27,AMBER,True)
    im.save("assets/architecture.png")

if __name__=="__main__":
    concept(); architecture(); print("wrote assets/concept.png assets/architecture.png")
