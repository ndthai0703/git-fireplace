"""Git Fireplace – standard library only."""
import argparse, datetime, json, os, random, re, sys
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen
from math import atan2, hypot, pi, sin

# ===== CẤU HÌNH LINK =====
# Ghi đè bằng biến môi trường SOCIAL_LINKS hoặc tham số --links, tối đa 3 mục "Nhãn=URL",
# cách nhau bằng dấu ";" hoặc xuống dòng. {username} được thay bằng GitHub username.
DEFAULT_LINKS = 'LinkedIn; Instagram; GitHub'
# Dùng khi một mục chỉ có nhãn, không có URL.
FALLBACK_URLS = {
    'github': 'https://github.com/{username}',
    'linkedin': 'https://www.linkedin.com/',
    'instagram': 'https://www.instagram.com/',
    'youtube': 'https://www.youtube.com/',
}

QUERY = """
query($login:String!, $from:DateTime!, $to:DateTime!){
 user(login:$login){
  contributionsCollection(from:$from,to:$to){
   totalCommitContributions totalPullRequestContributions
  }
 }
}"""


def parse_links(text, login):
    """Trả về (danh sách (nhãn, url), danh sách nhãn đang dùng link trang chủ tạm)."""
    items = [item.strip() for item in re.split(r'[;\n]', text or DEFAULT_LINKS) if item.strip()]
    if not 1 <= len(items) <= 3:
        raise ValueError('Provide 1 to 3 links as "Label=URL", separated by ";"')
    links, placeholders = [], []
    for item in items:
        label, _, url = (part.strip() for part in item.partition('='))
        if not 1 <= len(label) <= 16 or not label.isprintable():
            raise ValueError(f'Label must be 1-16 characters: {label!r}')
        if not url:
            url = FALLBACK_URLS.get(label.lower(), '')
            if label.lower() != 'github' and url:
                placeholders.append(label)
        url = url.replace('{username}', login)
        if not re.fullmatch(r'(https?://|mailto:)\S+', url):
            raise ValueError(f'{label}: URL must start with https://, http:// or mailto:')
        for char in '()<>':
            url = url.replace(char, f'%{ord(char):02X}')
        links.append((label, url))
    return links, placeholders


def fetch(login, token):
    """Số commit và PR trong 7 ngày gần nhất."""
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    variables = {'login':login, 'from':(now-datetime.timedelta(days=7)).isoformat(),
                 'to':now.isoformat()}
    request = Request('https://api.github.com/graphql',
                      json.dumps(dict(query=QUERY, variables=variables)).encode(),
                      {'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    with urlopen(request,timeout=30) as response:
        result = json.load(response)
    if result.get('errors'):
        raise RuntimeError(result['errors'][0]['message'])
    user = result['data']['user']
    if not user:
        raise ValueError('Unknown GitHub user')
    stats = user['contributionsCollection']
    return stats['totalCommitContributions'],stats['totalPullRequestContributions']


# Kích thước khung vẽ (đơn vị pixel-art); ảnh xuất ra được phóng to SCALE lần.
WIDTH, HEIGHT, SCALE = 480, 238, 3

# Sprite pixel: mỗi ký tự là 1 ô, '.' là trong suốt.
MUG = (
    '.ooooooooo....',
    'occwwccwwco...',
    'otttttttttooo.',
    'otltttttttotto',
    'otltwtwttto.to',
    'otltwwwttto.to',
    'otlttwtttttto.',
    'otltttttttooo.',
    '.otttttttdo...',
    '..ooooooooo...',
)
MUG_COLORS = {'o':'2a171b', 't':'2f7f7a', 'd':'1f5a5c', 'l':'6fc0ae', 'c':'7a4327', 'w':'fff6e4'}

# Icon 9x9 trên bảng gỗ: biểu tượng chung theo loại trang.
ICONS = {
    'linkedin': ('...ooo...','..ooooo..','..ooooo..','...ooo...','.........',
                 '..ooooo..','.ooooooo.','ooooooooo','ooooooooo'),   # hồ sơ cá nhân
    'instagram': ('.........','..ooo....','ooooooooo','ooo...ooo','oo..o..oo',
                  'oo.ooo.oo','oo..o..oo','ooo...ooo','ooooooooo'),   # máy ảnh
    'github': ('.........','......o..','..o..o.o.','.o...o..o','o...o...o',
               '.o..o..o.','..o.o.o..','..o......','.........'),     # </>
    'youtube': ('.........','oooooo...','oooooo..o','oooooo.oo','oooooooo.',
                'oooooo.oo','oooooo..o','oooooo...','.........'),     # máy quay
    'portfolio': ('.........','...ooo...','...o.o...','ooooooooo','ooooooooo',
                  'oooo.oooo','ooooooooo','ooooooooo','.........'),   # cặp
    'email': ('.........','ooooooooo','oo.....oo','o.o...o.o','o..o.o..o',
              'o...o...o','o.......o','ooooooooo','.........'),
    'link': ('.........','....oooo.','...o...o.','..ooo..o.','.o.o.o.o.',
             '.o..ooo..','.o...o...','.oooo....','.........'),
}


class Pix:
    """Lưới pixel nhỏ: vẽ hình theo lớp, lớp sau đè lớp trước."""
    def __init__(self):
        self.p = {}

    def shape(self,inside,box,color,edge=None):
        x0,y0,x1,y1 = box
        cells = {(x,y) for x in range(x0,x1+1) for y in range(y0,y1+1) if inside(x,y)}
        for x,y in cells:
            border = any(n not in cells for n in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)))
            self.p[x,y] = edge if edge and border else (color(x,y) if callable(color) else color)

    def oval(self,cx,cy,rx,ry,color,edge=None):
        self.shape(lambda x,y:((x-cx)/rx)**2+((y-cy)/ry)**2<=1,
                   (int(cx-rx)-1,int(cy-ry)-1,int(cx+rx)+1,int(cy+ry)+1),color,edge)

    def dots(self,color,*points):
        for point in points:
            self.p[point] = color

    def runs(self):
        for y,x in sorted((y,x) for x,y in self.p):
            color = self.p[x,y]
            if self.p.get((x-1,y))!=color:
                w = 1
                while self.p.get((x+w,y))==color:
                    w += 1
                yield x,y,w,color


def mix(a,b,t):
    """Pha màu hex a sang b theo tỉ lệ t (0..1)."""
    return ''.join(f'{round(int(a[i:i+2],16)*(1-t)+int(b[i:i+2],16)*t):02x}' for i in (0,2,4))


def nearest(x,y,ax,ay,bx,by):
    """Điểm gần (x,y) nhất trên đoạn thẳng AB và vị trí 0..1 của nó."""
    t = ((x-ax)*(bx-ax)+(y-ay)*(by-ay))/((bx-ax)**2+(by-ay)**2)
    t = min(1,max(0,t))
    return ax+(bx-ax)*t,ay+(by-ay)*t,t


def firebox_pix():
    """Hốc lò lùi sâu: vách sau, hai vách bên và đáy lò, sáng dần về phía lửa."""
    box = Pix()

    def opening(x,y):
        return abs(x-180)<=76 and y<=170 and (y>=112 or ((x-180)/76)**2+((y-112)/30)**2<=1)

    def color(x,y):
        dx = x-180
        back = abs(dx)<=60 and y<=150 and (y>=114 or (dx/60)**2+((y-114)/22)**2<=1)
        if back:                                  # vách sau
            row,col = y//8,(x+12*(y//8%2))//22
            base = ['4a2224','3f1d21','552728'][(row*5+col*3)%3]
            if y%8==0 or (x+12*(row%2))%22==0:
                base = '1d0d11'
            elif y%8==1:
                base = mix(base,'a0503a',.35)
            depth = .12
        elif y>150 and abs(dx)<=60+(y-150):       # đáy lò lát đá, có phối cảnh
            seam = y in (151,158) or abs(dx*60/(60+(y-150))+9)%18<1
            base = '2a1216' if seam else '8a5348' if y>158 else '6e3e39'
            if y in (152,159):
                base = 'ab6e58'
            depth = 0
        else:                                     # hai vách bên, tối hơn
            slope = y-(abs(dx)-60)*.55
            base = '1a0b0f' if int(slope)%9==0 else '351719'
            if abs(dx)>71:
                base = mix(base,'0d0508',.55)
            depth = .2
        heat = max(0,1-hypot(dx/82,(y-156)/66))
        band = int(heat*7)/7                      # chia bậc kiểu pixel art
        return mix(mix(base,'0b0407',depth+(.35 if y<100 else 0)),'ff7a22',band*.55)

    box.shape(opening,(104,80,256,170),color)
    return box


def arch_pix():
    """Vòm và hai trụ gạch nổi khối, mép hướng vào lửa được viền sáng."""
    arch = Pix()

    def inner(x,y):
        return abs(x-180)<76 and (y>=112 or ((x-180)/76)**2+((y-112)/30)**2<1)

    def ring(x,y):
        outer = abs(x-180)<=90 and (y>=112 or ((x-180)/90)**2+((y-112)/44)**2<=1)
        return outer and y<=170 and not inner(x,y)

    def brick(x,y):
        if y>=112:
            return ('p',x<180,(y-112)//10),(y-112)%10==0
        angle = atan2((112-y)/37,(x-180)/83)/pi*19
        return ('a',int(angle)),False

    def color(x,y):
        key,seam = brick(x,y)
        if seam or brick(x+1,y)[0]!=key:
            return '3a1a1d'
        base = ['a9502f','b85a33','9d482d'][key[-1]%3]
        towards = 1 if x<180 else -1
        if any(inner(x+towards*d,y+d) for d in (1,2)):
            return 'ffb45e' if inner(x+towards,y+1) else 'e8823f'
        if y>=112 and (y-112)%10==1 or y<112 and not ring(x,y-2):
            return mix(base,'ffc98a',.4)          # cạnh trên bắt sáng
        if y>=112 and (y-112)%10>=8 or y<112 and not ring(x-towards*2,y-2):
            return mix(base,'2a0f14',.45)         # cạnh dưới đổ bóng
        return base

    arch.shape(ring,(90,68,270,170),color,'2c1317')
    return arch


def stocking_pix(side,main):
    """Tất len phồng 3D; side=1 mũi quay phải, -1 quay trái. Gốc (0,0) là móc treo."""
    line = '3a141b'
    sock,cuff = Pix(),Pix()
    parts = ((0,12,0,27,8.6),(0,29,12,33,7.2))

    def closest(x,y):
        best = None
        for ax,ay,bx,by,r in parts:
            cx,cy,_ = nearest(x,y,ax*side,ay,bx*side,by)
            d = hypot(x-cx,y-cy)/r
            if best is None or d<best[0]:
                best = (d,(x-cx)/r,(y-cy)/r)
        return best

    def wool(x,y):
        d,u,v = closest(x,y)
        shade = u*.75+v*.65+((x+y)%2)*.08
        local = x*side
        cream = local>10.5 or (local<-2 and y>30)   # mũi và gót
        tones = (('fff6df','f7e2b8','dcbb8e','b08a68') if cream else
                 (mix(main,'ffd9b0',.32),main,mix(main,'250a14',.3),mix(main,'250a14',.55)))
        return tones[0 if shade<-.45 else 1 if shade<.12 else 2 if shade<.55 else 3]

    sock.shape(lambda x,y:closest(x,y)[0]<=1,(-22,6,22,42),wool,line)
    for dx,dy in ((0,-4),(0,-3),(0,-2),(0,2),(0,3),(0,4),(-4,0),(-3,0),(-2,0),(2,0),(3,0),(4,0),
                  (-3,-3),(-2,-2),(2,2),(3,3),(3,-3),(2,-2),(-2,2),(-3,3),(0,0),(1,0),(-1,0),(0,1),(0,-1)):
        sock.p[dx,23+dy] = 'ffe2a0'

    def puff(x,y):
        v = (y-9)/6+x/26
        return 'fffaf0' if v<-.35 else 'fbeed3' if v<.3 else 'e2c9a4' if v<.75 else 'bd9d7e'
    cuff.shape(lambda x,y:(abs(x)/12.4)**6+(abs(y-9)/5.8)**4<=1,(-13,3,13,15),puff,line)
    for x in range(-9,11,4):
        cuff.p[x,8] = cuff.p[x,11] = 'd9bd99'
    sock.p.update({(x,y):mix(sock.p[x,y],'250a14',.45) for x in range(-10,11) for y in (15,16)
                   if (x,y) in sock.p})           # bóng của cổ tất
    sock.p.update(cuff.p)
    return sock


def burning_log(pix,ax,ay,bx,by,r):
    """Khúc củi tròn nằm nghiêng, đầu B là mặt cắt."""
    def inside(x,y):
        cx,cy,_ = nearest(x,y,ax,ay,bx,by)
        return hypot(x-cx,y-cy)<=r

    def bark(x,y):
        _,cy,t = nearest(x,y,ax,ay,bx,by)
        v = (y-cy)/r
        if v<-.45:
            return 'f08a38' if (x+y)%7 else 'ffc460'
        if (x*3+int(v*4))%9==0:
            return '2b1210'
        return '8a4a28' if v<.1 else '603020' if v<.55 else '3d1c16'
    pix.shape(inside,(int(min(ax,bx)-r)-1,int(min(ay,by)-r)-1,int(max(ax,bx)+r)+1,int(max(ay,by)+r)+1),
              bark,'200c0c')
    pix.oval(bx,by,r*.82,r,'d9924c','2b1210')
    pix.oval(bx,by,r*.4,r*.5,'8f5129')
    pix.dots('ffd08a',(int(bx),int(by)))


def smooth(points,steps=8):
    """Đường cong kín Catmull-Rom đi qua các điểm."""
    out,n = [],len(points)
    for i in range(n):
        p0,p1,p2,p3 = (points[(i+k-1)%n] for k in range(4))
        for s in range(steps):
            t = s/steps
            out.append(tuple(.5*(2*p1[a]+(p2[a]-p0[a])*t+(2*p0[a]-5*p1[a]+4*p2[a]-p3[a])*t*t
                             +(3*p1[a]-p0[a]-3*p2[a]+p3[a])*t**3) for a in (0,1)))
    return out


def area(points):
    """Tập pixel nằm trong đa giác."""
    edges = list(zip(points,points[1:]+points[:1]))
    cells = set()
    for y in range(int(min(p[1] for p in points))-1,int(max(p[1] for p in points))+2):
        xs = sorted(ax+(y-ay)*(bx-ax)/(by-ay) for (ax,ay),(bx,by) in edges if (ay>y)!=(by>y))
        for left,right in zip(xs[::2],xs[1::2]):
            cells.update((x,y) for x in range(int(left),int(right)+2) if left<=x<=right)
    return cells


def relief(cells,radius):
    """Thổi phồng một hình phẳng: trả về độ cao mỗi pixel để tính hướng bề mặt."""
    depth,edge,d = {},{c for c in cells if any((c[0]+i,c[1]+j) not in cells
                      for i,j in ((1,0),(-1,0),(0,1),(0,-1)))},1
    while edge:
        depth.update(dict.fromkeys(edge,d))
        edge = {n for x,y in edge for n in ((x+1,y),(x-1,y),(x,y+1),(x,y-1),
                (x+1,y+1),(x-1,y-1),(x+1,y-1),(x-1,y+1)) if n in cells and n not in depth}
        d += 1
    height = {c:radius*(1-(1-min(1,d/radius))**2)**.5 for c,d in depth.items()}
    for _ in range(4):                      # làm mượt để chuyển sắc không gợn
        height = {(x,y):(2*h+sum(height.get(n,0) for n in ((x+1,y),(x-1,y),(x,y+1),(x,y-1))))/6
                  for (x,y),h in height.items()}
    return height


def cat_layers():
    """Mèo cam cuộn tròn, trả về (thân, đuôi + chân + đầu); lưới 128x76, vẽ ở tỉ lệ 0.5."""
    ginger = ('8a3612','ac4a17','cb641d','e27d25','f0942e','fbad41','ffc862')
    stripe = ('6b2710','852f12','9f3f16','b9521a','cc6520','e07c2a','ee983c')
    cream = ('a87666','c69c86','dfbfa4','efd9c0','fbead3','fff5e6','ffffff')
    line,soft,rim = '521e10','8a3a17','ffdf8c'
    body,front = Pix(),Pix()

    def part(layer,points,ramp,radius,marks=None,outline=True):
        cells = area(smooth(points))
        height = relief(cells,radius)

        def shade(x,y):
            dx = (height.get((x+1,y),0)-height.get((x-1,y),0))/2
            dy = (height.get((x,y+1),0)-height.get((x,y-1),0))/2
            length = (dx*dx+dy*dy+1)**.5
            light = max(0,(-.55*dx+.62*dy+.56)/length)          # lửa hắt từ trên-phải
            value = min(1,max(0,.2+.74*light))*(len(ramp)-1)
            value += ((x+y)%2-.5)*.22                            # dither rất nhẹ
            return min(len(ramp)-1,max(0,round(value)))

        for x,y in cells:
            colors = stripe if marks and marks(x,y) else ramp
            layer.p[x,y] = colors[shade(x,y)]
        if not outline:
            return cells
        for x,y in cells:
            sides = [(i,j) for i,j in ((1,0),(-1,0),(0,1),(0,-1)) if (x+i,y+j) not in cells]
            if sides:
                lit = any(i==1 or j==-1 for i,j in sides) and (0,1) not in sides
                layer.p[x,y] = soft if lit else line
                inner = (x-1,y) if (1,0) in sides else (x,y+1)
                if lit and inner in cells and ramp is not cream:
                    layer.p[inner] = rim                          # viền sáng ấm
        return cells

    def shadow(layer,cells,dx,dy):
        for (x,y),color in list(layer.p.items()):
            if (x,y) not in cells:
                if (x-dx,y-dy) in cells:
                    layer.p[x,y] = mix(color,'4a1408',.34)
                elif (x-2*dx,y-2*dy) in cells:
                    layer.p[x,y] = mix(color,'4a1408',.16)

    def stroke(layer,points,color,only=None):
        for (ax,ay),(bx,by) in zip(points,points[1:]):
            n = int(max(abs(bx-ax),abs(by-ay)))+1
            for i in range(n+1):
                cell = (round(ax+(bx-ax)*i/n),round(ay+(by-ay)*i/n))
                if only is None or cell in only:
                    layer.p[cell] = color

    def wedge(x,y,tip_x,tip_y,base_x,base_y,width):
        """Vằn thuôn: rộng ở gốc, nhọn dần về ngọn."""
        cx,cy,t = nearest(x,y,base_x,base_y,tip_x,tip_y)
        return hypot(x-cx,y-cy)<=width*(1-t)+.4

    # 1. Thân + mông là MỘT khối tròn liền.
    stripes = ((66,24,60,6,3.6),(78,27,73,3,4),(92,22,90,3,3.2),(105,28,111,11,3.2),
               (112,42,124,33,2.6))
    back = part(body,[(32,24),(48,13),(68,4),(88,4),(106,11),(118,26),(124,44),(122,59),
                      (108,70),(82,72),(52,69),(30,60),(24,42)],ginger,22,
                lambda x,y:any(wedge(x,y,*s) for s in stripes))
    # Nếp đùi sau: chỉ là một nét mảnh, mềm.
    crease = [(100,27),(92,26),(85,30),(80,38),(78,48),(79,59)]
    stroke(body,crease,soft,back)
    stroke(body,[(x+1,y+1) for x,y in crease],'f8a53a',back)
    stroke(body,[(84,41),(88,43),(93,44)],'c4601d',back)

    # 2. Đuôi vắt sát thân, chóp trắng.
    tail_line = [(121,46),(116,59),(103,64),(88,65),(74,65),(64,64)]
    tail_points = [(121,42),(125,52),(119,64),(105,71),(86,73),(69,72),(58,69),(56,64),
                   (61,59),(72,58),(88,58),(103,57),(112,51),(116,42)]
    tail = area(smooth(tail_points))
    shadow(body,tail,-1,-2)
    part(front,tail_points,ginger,7,
         lambda x,y:x<=113 and (x+(y-64)//3)%14<6 or x>113 and (y%12)<4)
    part_tip = {c for c in tail if c[0]<71+(c[1]%5>2)}
    for x,y in part_tip:
        if front.p[x,y] not in (line,soft):
            front.p[x,y] = cream[5 if y<63 else 4 if y<68 else 2]

    # 3. Hai chân trước trắng.
    for px in (19,44):
        part(front,[(px-10,66),(px-7,61),(px,59),(px+7,61),(px+10,66),(px+7,71),(px,73),(px-7,71)],
             cream,7)
        for toe in (-3,3):
            stroke(front,[(px+toe,68),(px+toe,71)],'b98b78')

    # 4. Đầu tì lên chân, tai bo mềm.
    for outer,inner in (([(9,35),(7,21),(8,11),(12,11),(20,17),(27,25),(20,30)],
                         [(11,28),(11,16),(14,16),(21,24),(16,29)]),
                        ([(39,25),(46,17),(54,11),(58,12),(59,22),(58,36),(49,30)],
                         [(45,25),(53,16),(55,17),(55,30),(50,28)])):
        part(front,outer,ginger,5)
        part(front,inner,('8f3a44','b85260','d96d77','ec858c','f79da0','ffb3b0','ffc9c2'),4,outline=False)

    head_points = [(6,40),(10,30),(20,23),(33,21),(46,24),(56,33),(61,44),(58,52),(49,59),
                   (34,64),(19,60),(8,52),(5,46)]
    shadow(body,area(smooth(head_points)),2,1)
    marks = ((27,35,26,20,1.8),(33,36,33,19,1.9),(40,35,42,20,1.8),
             (14,44,5,41,1.4),(14,49,6,50,1.3),(52,44,62,41,1.4),(52,49,61,50,1.3))
    head = part(front,head_points,ginger,15,lambda x,y:any(wedge(x,y,*s) for s in marks))
    # Mõm + cằm trắng, mép chuyển mềm.
    muzzle = area(smooth([(9,50),(18,47),(24,42),(29,40),(33,43),(37,40),(42,42),(48,47),
                          (55,49),(47,57),(34,62),(20,58)]))&head
    for x,y in muzzle:
        if front.p[x,y] not in (line,soft):
            edge = any((x+i,y+j) not in muzzle for i,j in ((1,0),(-1,0),(0,-1)))
            front.p[x,y] = 'ffdcae' if edge else cream[5 if y<52 else 4 if y<58 else 3]

    # Mắt nhắm cong mềm, mũi hồng, miệng.
    for ex in (20,47):
        stroke(front,[(ex-6,41),(ex-4,43),(ex-1,44),(ex+2,44),(ex+5,42),(ex+6,41)],line)
        stroke(front,[(ex-3,44),(ex+2,45)],line)
        stroke(front,[(ex-4,39),(ex,40),(ex+4,39)],'ffc25a')
    for y,half in ((47,3),(48,2),(49,1),(50,0)):
        stroke(front,[(33-half,y),(33+half,y)],'e2646c' if y>47 else 'f4868a')
    front.dots('ffc4c0',(32,47),(33,47))
    stroke(front,[(33,51),(33,53)],'8a4234')
    stroke(front,[(28,53),(30,55),(33,53),(36,55),(38,53)],'8a4234')
    front.dots('f29a76',(11,47),(12,47),(12,48),(13,47),(53,47),(54,47),(54,48),(55,47))

    # Ria trắng mảnh.
    for start,mid,end in (((19,51),(11,49),(3,49)),((19,54),(11,55),(4,58)),
                          ((47,51),(55,49),(64,49)),((47,54),(55,55),(62,58))):
        stroke(front,[start,mid,end],'fff3e0')
    return body,front


def tree_pix(rng):
    """Cây thông 6 tầng, tâm x=0, đỉnh y=0."""
    tree = Pix()
    for i in reversed(range(6)):
        top,bottom,half = i*13,i*13+27,12+i*5.2

        def inside(x,y,top=top,bottom=bottom,half=half):
            f = (y-top)/(bottom-top)
            jag = (0,1,2,4,2,1)[(x+60)%6]
            return 0<=f and y<=bottom-4+jag-(abs(x)/half)*-2 and abs(x)<=half*f**.85+(y%3==0)

        def needles(x,y,top=top,bottom=bottom):
            if y>bottom-5:
                return rng.choice(['1f5331','19452b'])
            if (x*2+y*3)%11<2:
                return '4f9148' if x<6 else '2f6b39'
            return rng.choice(['2c6a38','347a3d','2c6a38'] if x<0 else ['23583a','1f5030','2a6336'])
        tree.shape(inside,(-42,top,42,bottom+6),needles,'0f2a1e')
    return tree


def log_pix():
    """Mặt cắt khúc gỗ 13x13: vỏ sần, vòng năm đồng tâm và vết nứt."""
    log = Pix()
    log.oval(6,6,6.4,6.4,'6b3a22','2b1412')
    for r,color in ((5,'f0bd76'),(3.9,'b8743a'),(3,'eab06a'),(1.9,'a9662f'),(1,'f6cc8a')):
        log.oval(6,6,r,r,color)
    log.dots('6e3a1f',(6,6),(7,7),(8,8),(9,9))
    log.dots('ffe0a8',(3,3),(4,2),(2,4))
    return log


STYLE = """
@keyframes blaze{0%,100%{transform:scale(1)}35%{transform:scale(.92,1.09)}70%{transform:scale(1.06,.91)}}
@keyframes pulse{from{opacity:.51}to{opacity:1}}
@keyframes drift{to{transform:translate(-4px,96px)}}
.fire{transform-box:fill-box;transform-origin:center bottom;animation:blaze .69s steps(4) infinite}
.light{animation:pulse 1.5s steps(5) infinite alternate}
.snow{animation:drift 9s linear infinite}
.ember{animation:float 3s linear infinite}
.warmth{animation:flicker 1.38s steps(6) infinite}
.breathe{transform-box:fill-box;transform-origin:center bottom;animation:breathe 3.6s ease-in-out infinite}
.steam{animation:steam 2.8s steps(14) infinite}
.zzz{animation:doze 3.6s linear infinite}
@keyframes flicker{0%,100%{opacity:.7}20%{opacity:1}45%{opacity:.76}65%{opacity:.93}85%{opacity:.64}}
@keyframes float{0%{transform:translate(0,0);opacity:0}12%{opacity:1}35%{transform:translate(4px,-18px)}65%{transform:translate(-3px,-35px);opacity:.85}100%{transform:translate(3px,-55px);opacity:0}}
@keyframes breathe{0%,100%{transform:scale(1,1)}50%{transform:scale(1.02,1.06)}}
@keyframes steam{0%{transform:translate(0,0);opacity:0}25%{opacity:.8}60%{transform:translate(3px,-9px)}100%{transform:translate(-1px,-17px);opacity:0}}
@keyframes doze{0%{transform:translate(0,0);opacity:0}30%{opacity:.9}100%{transform:translate(8px,-14px);opacity:0}}
@media(prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def render(login,links,commits,prs):
    rng = random.Random(16)
    pick,rand = rng.choice,rng.randrange
    svg = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH*SCALE}" height="{HEIGHT*SCALE}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" shape-rendering="crispEdges">
<title>{escape(login)} · {commits} commits · {prs} PRs · 7 days</title>
<style>{STYLE}</style>
<defs>
<radialGradient id="warm"><stop stop-color="#ffdf65"/><stop offset=".42" stop-color="#ff731d" stop-opacity=".65"/><stop offset="1" stop-color="#ff5500" stop-opacity="0"/></radialGradient>
<radialGradient id="hearthlight"><stop stop-color="#ffb347" stop-opacity=".34"/><stop offset=".5" stop-color="#ff7a1f" stop-opacity=".17"/><stop offset="1" stop-color="#ff6a00" stop-opacity="0"/></radialGradient>
<radialGradient id="vignette" cx=".42" cy=".6" r=".72"><stop offset=".5" stop-color="#0d0609" stop-opacity="0"/><stop offset=".78" stop-color="#0d0609" stop-opacity=".22"/><stop offset="1" stop-color="#0d0609" stop-opacity=".62"/></radialGradient>
<clipPath id="window"><rect x="381" y="6" width="94" height="93"/></clipPath>
</defs>''']
    add = svg.append

    def rect(x,y,w,h,color,attr=''):
        add(f'<path fill="#{color}" d="M{x} {y}h{w}v{h}h-{w}Z" {attr}/>')

    def words(x,y,s,color='361c20'):
        add(f'<text x="{x}" y="{y}" font-family="monospace" font-weight="bold" font-size="7" text-anchor="middle" fill="#{color}">{s}</text>')

    def glow(x,y,r):
        add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#warm)"/>')

    def sprite(x,y,rows,colors):
        for j,row in enumerate(rows):
            start = 0
            for i in range(1,len(row)+1):
                if i==len(row) or row[i]!=row[start]:
                    if row[start]!='.':
                        rect(x+start,y+j,i-start,1,colors[row[start]])
                    start = i

    def blit(pix,color=None):
        # Gộp mọi pixel cùng màu vào một <path> để file SVG nhẹ hơn.
        paths = {}
        for x,y,w,c in pix.runs():
            paths.setdefault(color or c,[]).append(f'M{x} {y}h{w}v1h-{w}Z')
        for c,d in paths.items():
            add(f'<path fill="#{c}" d="{"".join(d)}"/>')

    def bulb(x,y,i):
        add(f'<g class="light" style="animation-delay:-{i%9*.3:.1f}s">')
        glow(x,y,7)
        rect(x-1,y-2,3,4,pick(['ffca40','ff8846','fff46e','ff6363']))
        rect(x,y-1,1,2,'fffadd')
        add('</g>')

    rect(0,0,WIDTH,HEIGHT,'28191e')
    for y in range(0,HEIGHT,14):
        rect(0,y,480,13,pick(['54302a','62392d','4b2a28']) if y<168 else '84462b')
        rect(0,y,480,1,'995435')
        for _ in range(19):
            rect(rand(480),y+rand(2,13),rand(2,32),1,pick(['422527','76412f']))
    rect(375,0,105,107,'2c1c22')
    rect(381,6,94,93,'172946')
    add('<g clip-path="url(#window)">')
    for x in range(381,490,3):
        y = int(59+13*sin(x*.1)+rand(4))
        rect(x,y,3,100-y,'36517a')
        rect(x,y,3,5,'98bbd1')
    for x in range(382,483,11):
        for j in range(11):
            rect(x-j,65+j*3+int(7*sin(x)),2*j+1,4,'122538')
    for i in range(3):
        add(f'<g class="snow" style="animation-duration:{6+i*3}s">')
        for _ in range(38):
            x,y = rand(381,481),rand(6,102)
            for k in range(2):
                rect(x+k*4,y-96*k,1+i%2,1+i%2,'dfedff')
        add('</g>')
    add('</g>')
    for x in (377,425,474):
        rect(x,2,5,100,'75422d')
        rect(x,2,1,100,'bc7750')
    rect(378,49,102,5,'66352b')
    rect(372,101,108,7,'a65d36')
    rect(379,98,101,3,'d4ebec')

    def bricks(x,y,w,rows,dark=False):
        rect(x,y,w,rows*10,'351e23')
        for j in range(rows):
            for a in range(x-12*(j%2),x+w,24):
                start = max(x,a)
                width = min(x+w,a+23)-start
                top = y+10*j
                rect(start,top,width,9,pick(['482327','392024','502825'] if dark else ['873f2c','99482e','73372b','a35637']))
                rect(start,top,width,1,'643226' if dark else 'd0855a')
                rect(start,top+1,1,7,'bd6c46')
                rect(start,top+8,width,1,'5d2a24')
                rect(start+width-1,top+1,1,8,'6a3027')
                rect(start+2,top+rand(3,8),rand(2,8),1,'381c22' if dark else '6a3027')
    bricks(83,-4,192,6)
    bricks(42,55,276,12)
    # Bóng của bệ đổ xuống tường gạch.
    add('<rect x="42" y="66" width="276" height="7" fill="#1a080c" opacity=".45"/>')
    blit(firebox_pix())
    blit(arch_pix())
    # Gờ đá chắn phía trước lòng lò.
    rect(104,164,152,7,'2c1317')
    for x in range(104,256,19):
        rect(x,165,18,2,'f0a25c')
        rect(x,167,18,3,'9a4c31')
        rect(x,169,18,1,'6a2f26')
    # Chân đế hai trụ gạch.
    for x in (87,253):
        rect(x,159,20,12,'2c1317')
        rect(x+1,160,18,3,'e59657')
        rect(x+1,160,18,1,'ffc58a')
        rect(x+1,163,18,7,'a04f30')
        rect(x+1,168,18,2,'6a2f26')
    # Bệ lò: mặt trên bắt sáng, mặt trước đổ bóng.
    rect(22,170,316,17,'2c1317')
    for x in range(24,336,24):
        w = min(23,336-x)
        rect(x,171,w,5,'d8905a')
        rect(x,171,w,1,'ffc58a')
        rect(x,176,w,9,'8d4630')
        rect(x,176,w,1,'b5653f')
        rect(x,183,w,2,'5d2a24')
        rect(x+w-1,171,1,14,'4a2020')
    rect(22,186,316,47,'552126')
    rect(28,188,304,43,'cc7943')
    rect(32,191,296,37,'8e3024')
    for x in range(37,321,9):
        rect(x,193,4,2,'f0a356')
        rect(x,224,4,2,'f0a356')
    for y in range(188,231,4):
        rect(16,y,6,2,'e1b16e')
        rect(338,y,6,2,'e1b16e')
    rect(21,42,318,24,'311e21')
    rect(24,43,312,19,'95502d')
    for i in range(3):
        x = 78+102*i
        rect(x-49,45,98,16,'492329')
        rect(x-48,46,96,13,'ebb16c')
        rect(x-47,46,94,1,'ffdd94')
        for dx,dy in ((-45,48),(43,48),(-45,56),(43,56)):
            rect(x+dx,dy,2,2,'8a5432')
        label = links[i][0] if i<len(links) else '✦'
        icon = ICONS.get(label.lower(), ICONS['link'])
        width = len(label)*4.2
        start = round(x-(width+13)/2) if i<len(links) else x
        if i<len(links):
            for j,row in enumerate(icon):
                for k,char in enumerate(row):
                    if char=='o':
                        rect(start+k,48+j,1,1,'6b2a20')
            words(start+13+width/2,55.5,escape(label))
        else:
            words(x,55.5,label)
    for i,x in enumerate((78,180,282)):
        sock = stocking_pix(-1 if i==0 else 1,'2a7a55' if i==1 else 'c8302f')
        add(f'<g transform="translate({x} 65)">')
        for dx,dy,alpha in ((6,5,.22),(4,3,.28)):   # bóng đổ mềm trên tường
            add(f'<g transform="translate({dx} {dy})" opacity="{alpha}">')
            blit(sock,'12050a')
            add('</g>')
        rect(-1,0,3,5,'e1b16e')
        blit(sock)
        add('</g>')
    for x in (49,62,291,304):
        y = 19 if x in (49,304) else 25
        rect(x-3,y,7,19,'e4af69')
        rect(x-2,y,4,19,'fff2bf')
        glow(x,y-4,17)
        rect(x-1,y-7,3,6,'fffdae','class="light"')
    for j in range(380):
        x = rand(17,344)
        y = round(35+3*sin(x*.072))+rand(-5,5)
        rect(x,y,rand(3,10),3,pick(['143526','1c492a','276333','486e2e']))
    for i in range(30):
        x = 22+i*11
        bulb(x,round(36+4*sin(x*.072)),i)

    # Cây thông và chậu.
    art = random.Random(7)
    add('<ellipse cx="427" cy="191" rx="30" ry="4" fill="#2a1518" opacity=".5"/>')
    rect(422,168,10,12,'4a2a1c')
    rect(414,176,26,4,'e08a52')
    rect(415,180,24,9,'b85c38')
    rect(417,189,20,3,'8c4029')
    rect(416,180,3,9,'d97b4b')
    add('<g transform="translate(427 80)">')
    blit(tree_pix(art))
    add('</g>')
    # Dây đèn võng theo từng tầng.
    colors = ['ffd04a','ff6a55','fff2a8','7fd0ff','ff9bd0']
    n = 0
    for y,half,count in [(98,8,4),(112,13,5),(126,18,6),(141,24,8),(156,29,9),(168,31,10)]:
        for k in range(count):
            t = 2*k/(count-1)-1
            x,by = round(427+t*half),round(y+4*(1-t*t)-t*3)
            rect(x-2,by-1,5,1,'12301f')
            add(f'<g class="light" style="animation-delay:-{n%7*.4:.1f}s">')
            add(f'<circle cx="{x+.5}" cy="{by+1}" r="6" fill="url(#warm)" opacity=".85"/>')
            rect(x,by,3,3,colors[n%5])
            rect(x,by,2,1,'fffdf0')
            add('</g>')
            n += 1
    # Quả châu tròn và hộp quà nhỏ.
    for k,(x,y) in enumerate([(424,93),(432,106),(419,118),(434,121),(413,133),(428,135),
                              (442,147),(407,149),(423,150),(400,160),(416,163),(438,161),(452,164)]):
        main,shade = [('e23b33','9c2026'),('3b8fc4','245a86'),('ffb52e','c47a17')][k%3]
        rect(x+1,y-1,2,1,'f6e3a1')
        if k%3==2:
            rect(x,y,5,5,main)
            rect(x+4,y,1,5,shade)
            rect(x,y+2,5,1,'fff1b0')
        else:
            rect(x+1,y,3,5,main)
            rect(x,y+1,5,3,main)
            rect(x+1,y+4,3,1,shade)
            rect(x+4,y+2,1,2,shade)
        rect(x+1,y+1,1,1,'ffffff')
    # Ngôi sao đỉnh cây.
    add('<g class="light">')
    glow(427,77,18)
    add('</g>')
    star = Pix()
    points = [(0,-10),(2.6,-3.4),(9.6,-3),(4.2,1.6),(6,8.4),(0,4.6),(-6,8.4),(-4.2,1.6),(-9.6,-3),(-2.6,-3.4)]

    def in_star(x,y):
        hit = False
        for (ax,ay),(bx,by) in zip(points,points[1:]+points[:1]):
            if (ay>y)!=(by>y) and x<ax+(y-ay)*(bx-ax)/(by-ay):
                hit = not hit
        return hit
    star.shape(in_star,(-10,-10,10,9),lambda x,y:'fff6b0' if x<=0 and y<=1 else 'ffd23f','a8641a')
    add('<g transform="translate(427 79)">')
    blit(star)
    add('</g>')

    # Giá củi: mỗi PR là một khúc gỗ (tối đa 12).
    add('<ellipse cx="356" cy="184" rx="37" ry="3" fill="#2a1518" opacity=".5"/>')
    rect(327,137,59,45,'2a1619')
    rect(327,137,59,3,'170b0e')
    rect(327,137,5,45,'3d211d')
    rect(381,137,5,45,'180c0f')
    log = log_pix()
    left = min(prs,12)
    for row,cap in enumerate((4,3,4,1)):
        here = min(left,cap)
        left -= here
        for k in range(here):
            x = round(330+(cap-here)*6.5+(4-cap)*6.5+13*k)
            add(f'<g transform="translate({x} {166-row*11})">')
            # Thân gỗ lùi vào trong tạo chiều sâu.
            for d in (3,2,1):
                add(f'<circle cx="{6.5+d}" cy="{6.5-d}" r="6" fill="#{'3a1d14' if d==3 else '5c2f1c'}" shape-rendering="auto"/>')
            blit(log)
            add('</g>')
    for x in (323,384):
        rect(x,129,6,52,'3a1f18')
        rect(x+1,130,4,53,'8d5230')
        rect(x+1,130,1,53,'c9854c')
        rect(x-1,126,8,5,'3a1f18')
        rect(x,127,6,3,'b57040')
    for y in (178,):
        rect(323,y,67,5,'3a1f18')
        rect(324,y+1,65,3,'8d5230')
        rect(324,y+1,65,1,'c9854c')
    rect(324,183,6,4,'3a1f18')
    rect(383,183,6,4,'3a1f18')

    # Bảng đếm PR treo ngay trên kệ củi.
    for x in (336,376):
        for y in range(124,130,2):
            rect(x,y,1,1,'e1b16e')
    rect(322,101,69,24,'402325')
    rect(323,102,67,21,'f1bd7c')
    rect(323,102,67,1,'ffdd94')
    words(356.5,112,f'+{prs} Logs')
    add(f'<text x="356.5" y="120" font-family="monospace" font-weight="bold" font-size="6" text-anchor="middle" fill="#7a3b26">PR Activity</text>')
    height = 15+min(60,commits)*.55
    add('<g class="light">')
    glow(180,151,int(47+height*.7))
    add('</g>')
    for x,scale in [(158,.66),(200,.74),(178,1),(188,.58),(169,.52)]:
        add(f'<g class="fire" style="animation-delay:-{x*.13:.2f}s">')
        for layer,c in enumerate(['f44d17','ff9218','ffda39','fff6ad']):
            n = max(2,round(height*scale*(1-layer*.21)/2))
            for k in range(n):
                f = k/n
                w = max(1,round((14-layer*3)*(1-f)**.65)+rand(-1,2))
                dx = round(5*sin(f*9+x)*f)
                rect(x-w+dx,149-2*k,2*w,3,c)
        add('</g>')
    # Củi đang cháy: khúc tròn bắt chéo, nằm trong lòng lò.
    add('<ellipse cx="180" cy="162" rx="46" ry="3" fill="#100406" opacity=".6"/>')
    pile = Pix()
    burning_log(pile,194,152,146,158,4.2)
    burning_log(pile,166,152,214,158,4.2)
    burning_log(pile,158,150,188,158,4)
    burning_log(pile,204,149,174,158,4)
    blit(pile)
    # Giá sắt đỡ củi.
    rect(138,161,85,3,'170a0d')
    rect(139,161,83,1,'8a5a52')
    for x in (138,219):
        rect(x,150,4,15,'170a0d')
        rect(x+1,151,1,12,'8a5a52')
        rect(x-1,147,6,5,'170a0d')
        rect(x,148,3,2,'c08a6a')
    # Than hồng rơi dưới giá.
    for x,y in ((149,163),(166,162),(180,163),(194,162),(208,163),(173,163),(201,163)):
        rect(x,y,4,1,'ff9a2e','class="light"')

    # Tàn lửa bay lên từ đống lửa.
    for j in range(22):
        size = 2 if j%3==0 else 1
        duration = 2.4+(j%5)*.35
        rect(150+rand(61),rand(122,148),size,size,pick(['ffe27a','ffc247','ff9a2e']),
             f'class="ember" style="animation-duration:{duration:.2f}s;animation-delay:-{j*.41:.2f}s"')

    # Cốc cacao nóng trên bệ lò.
    add('<g transform="translate(286 158) scale(1.3)">')
    sprite(0,0,MUG,MUG_COLORS)
    add('</g>')
    for j,(x,y) in enumerate([(290,155),(295,152),(292,148),(297,156)]):
        rect(x,y,2,3,'f4e6dc',f'class="steam" style="animation-delay:-{j*.7:.1f}s"')

    # Lớp sáng cam ấm toả ra trước miệng lò.
    add('<g style="mix-blend-mode:screen">')
    add('<ellipse class="warmth" cx="180" cy="154" rx="126" ry="74" fill="url(#hearthlight)"/>')
    add('<ellipse class="warmth" cx="180" cy="188" rx="160" ry="34" fill="url(#hearthlight)"/>')
    add('</g>')

    # Đệm nhỏ cho mèo.
    rect(29,213,69,15,'3f1a1d')
    rect(30,214,67,13,'3f7a4a')
    rect(32,216,63,9,'b8432f')
    for x in range(34,92,6):
        rect(x,219,3,3,'f0b45a')
    for y in range(215,227,3):
        rect(25,y,4,1,'e1b16e')
        rect(98,y,4,1,'e1b16e')
    add('<ellipse cx="62" cy="222" rx="35" ry="5.5" fill="#230b10" opacity=".4"/>')
    add('<ellipse cx="60" cy="221" rx="29" ry="3" fill="#160609" opacity=".65"/>')

    # Mèo cuộn tròn ngủ, thân phồng theo nhịp thở.
    body,front = cat_layers()
    add('<g transform="translate(31 186) scale(.5)">')
    add('<g class="breathe">')
    blit(body)
    add('</g>')
    blit(front)
    add('</g>')
    for j,(x,y,size,char) in enumerate([(40,191,6,'z'),(46,185,8,'z'),(53,179,10,'Z')]):
        add(f'<text class="zzz" style="animation-delay:-{(3-j)*1.2:.1f}s" x="{x}" y="{y}" font-family="monospace" font-weight="bold" font-size="{size}" fill="#fff0da">{char}</text>')

    add(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="url(#vignette)"/>')

    # Chữ thống kê vẽ sau cùng để không bị vignette làm tối.
    words(180,212,f'{commits} commits  •  {prs} PRs  •  last 7 days','ffdfa2')
    add('</svg>')
    return '\n'.join(svg)+'\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--username',default=os.getenv('GITHUB_USERNAME') or os.getenv('GITHUB_REPOSITORY_OWNER'))
    parser.add_argument('--links',default=os.getenv('SOCIAL_LINKS',''),
                        help='"Label=URL; Label=URL; Label=URL"')
    parser.add_argument('--demo',action='store_true')
    args = parser.parse_args()
    login = args.username or ('demo' if args.demo else '')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}',login):
        parser.error('Set GITHUB_USERNAME or --username')
    try:
        links,placeholders = parse_links(args.links,login)
    except ValueError as error:
        parser.error(str(error))
    if placeholders:
        print(f'Warning: no URL set for {", ".join(placeholders)}; linking to the site homepage. '
              'Set SOCIAL_LINKS or --links.', file=sys.stderr)
    if args.demo:
        commits,prs = 48,9
    else:
        token = os.getenv('GH_TOKEN') or os.getenv('GITHUB_TOKEN')
        if not token:
            parser.error('Set GH_TOKEN or GITHUB_TOKEN')
        commits,prs = fetch(login,token)
    svg = render(login,links,commits,prs)
    readme = Path('README.md')
    start,end = '<!-- fireplace:start -->','<!-- fireplace:end -->'
    if readme.exists():
        before = readme.read_text(encoding='utf-8')
        if start in before or end in before:
            if before.count(start)!=1 or before.count(end)!=1 or before.index(start)>before.index(end):
                parser.error('Check README.md fireplace markers')
            row = ' · '.join('[**{}**]({})'.format(re.sub(r'([\\\[\]*_`<>])',r'\\\1',label),url)
                             for label,url in links)
            block = f'![{commits} commits and {prs} PRs in 7 days](./fireplace.svg)\n\n{row}'
            if args.demo:
                block += '\n\n<sub>Demo · synthetic activity</sub>'
            after = before.split(start)[0]+start+'\n'+block+'\n'+end+before.split(end)[1]
            readme.write_text(after,encoding='utf-8')
    Path('fireplace.svg').write_text(svg,encoding='utf-8')


if __name__ == '__main__':
    main()
