"""Render the HFSS model delivery overview from saved AEDT views and PCB data."""
from pathlib import Path
import csv,json,math
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from PIL import Image
H=Path(__file__).resolve().parent
import sys
sys.path.insert(0,str(H.parents[3]/'src'))
from simads.reports.footer import draw_pdf_footer
V=H/'Views'
out=H.parents[3]/'docs'/'dsp_sim'/'BCM87803_HFSS_Models.pdf'
out.parent.mkdir(exist_ok=True)
for n,f in [('CN','msyh'),('CB','msyhbd')]:
 fm.registerFont(TTFont(n,'C:/Windows/Fonts/'+f+'.ttc'))
w,h=960,600
c=Canvas(str(out),pagesize=(w,h),pageCompression=1)
c.setTitle('BCM87803 高速互连仿真模型 | 全量版与 RX1 精简版')
c.setAuthor('ADS_AUTO_SIM')
ink='#142F40';blue='#126E79';gray='#506877';muted='#6F818B';orange='#BD4F27';line='#CBD9DD';pale='#E9F5F4';white='#FFFFFF'
def tx(x,y,s,size=13,color=ink,b=False,align='left'):
 s=str(s);font='CB' if b else 'CN'
 c.setFillColor(HexColor(color));c.setFont(font,size)
 L=fm.stringWidth(s,font,size)
 x=x-({'left':0,'right':L,'center':L/2}[align])
 if x<0 or x+L>960:print('overflow',s)
 c.drawString(x,h-y,s)
def rect(x,y,a,b,col):
 c.setFillColor(HexColor(col));c.rect(x,h-y-b,a,b,fill=1,stroke=0)
def ln(x,y,u,v,col=line,th=1):
 c.setStrokeColor(HexColor(col));c.setLineWidth(th);c.line(x,h-y,u,h-v)
def circle(x,y,r,col):
 c.setFillColor(HexColor(col));c.circle(x,h-y,r,fill=1,stroke=0)
def pic(stem,x,y,a,b,bounds=None):
 f=V/(stem+'.png');W,T=Image.open(f).size
 u,v,j,k=bounds or (0,0,W,T)
 scale=min(a/(j-u),b/(k-v));X=x+(a-(j-u)*scale)/2;Y=y+(b-(k-v)*scale)/2
 c.saveState();p=c.beginPath();p.rect(X,h-Y-(k-v)*scale,(j-u)*scale,(k-v)*scale);c.clipPath(p,stroke=0,fill=0)
 c.drawImage(str(f),X-u*scale,h-Y-(T-v)*scale,W*scale,T*scale,mask='auto');c.restoreState()
def top(stem,x,y,a,b):
 pic(stem,x,y,a,b,(554,420,2025,1814))
def page(num,tag,title,sub):
 rect(38,25,25,4,blue)
 tx(73,32,'BCM87803    /    HFSS 2026 R1    /    2026.12.19',10,blue,True)
 tx(922,32,tag,11,gray,True,'right')
 tx(38,78,title,28,ink,True)
 tx(39,106,sub,13,gray)
 ln(38,557,922,557)
 draw_pdf_footer(c,w,num,6,font="CN")
def block(x,y,t,ss):
 tx(x,y,t,15,blue,True)
 for i,s in enumerate(ss):tx(x,y+24+i*21,s,12.6)
def cap(x,y,s):
 tx(x,y,s,10.5,gray,False,'center')
def finish():c.showPage()
def ruler(x,y,a,text):
 ln(x,y,x+a,y,blue,1.4);ln(x,y-4,x,y+4,blue);ln(x+a,y-4,x+a,y+4,blue);tx(x+a/2,y-6,text,9,blue,True,'center')
def rows(name):
 with (H/name).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def tag(x,y,s,u,v):
 ln(x,y+5,u,v,ink,.8);circle(u,v,2.5,ink);tx(x,y,s,12,ink,True,'center')
def heading(x,y,t):tx(x,y,t,17,ink,True)
iso={'FullView':(255,555,2300,1795),'SlimView':(255,555,2300,1795)}
cut={'FullView':(0,400,2490,2010),'SlimView':(0,500,2530,2100)}
focus={'OSFP_close':(108,95,2510,1925),'OSFP_side':(565,657,2030,1535),'RFView_iso':(444,756,2150,1420),'RF_single':(924,540,1680,1610),'RF_top':(520,329,2060,1890)}
page(1,'模型总览','BCM87803 高速互连仿真模型','两版共用 J15 厂商加密连接器和 DSP 球顶参考面。精简版只保留 J15 到 U5 的一对差分线，图中粉色区域为原铜层开窗。')
for x,stem,title,desc,spec in [(38,'FullView','全量版  ·  J15 + J20 + J21','32 对差分线，覆盖光模块和两组射频接口。','4,498 个实体     /     3,317 个过孔     /     384 颗锡球'),(500,'SlimView','精简版  ·  J15 RX1','4 个单端口，提供 1 GHz 单点及 56 GHz 宽带工程。','625 个实体     /     378 个过孔     /     51 颗锡球')]:
 heading(x,147,title)
 pic(stem+'_iso',x,154,415,257,iso[stem])
 tx(x,440,desc,13,ink,True)
 tx(x,465,spec,11.8,gray)
ln(478,137,478,479)
rect(38,497,884,40,pale)
tx(52,522,'验证状态',12,blue,True)
tx(129,522,'独立 J20 已有 28 GHz 单点结果。全量版和精简版均提供 1 GHz 与宽带工程，板级传输和串扰仍待求解确认。',12)
finish()
page(2,'全量版   /   板级结构','三只连接器如何接入 DSP','J15 连接 16 对差分线，J20 和 J21 各连接 8 对。所有线路以 U5 为端点，DSP 内部有源通路不在模型中。')
top('FullView_top',52,138,410,388)
tag(89,166,'J20',161,249);tag(421,166,'J21',350,249);tag(349,360,'U5',260,359);tag(151,473,'J15',230,477)
cap(256,543,'All128 俯视图  ·  带连接器模型采用矩形地平面')
block(502,158,'J15  /  OSFP 光模块连接器',['采用厂商加密组件，保留模块侧 MCB。','板侧直接连接 PCB，32 个信号端口位于模块侧。'])
block(502,252,'J20、J21  /  射频连接器',['各有 16 路芯针、外导体和绝缘体。','射频侧设端口，板侧弹针接触铜焊盘。','32 个串联 AC 电容采用 100 nF 理想模型。'])
block(502,367,'U5  /  DSP 封装接口',['64 颗信号球和 320 颗地球组成板级过渡。','64 个 DSP 端口设在封装侧铜焊盘。'])
block(502,462,'PCB  /  TU933P',['五层铜，总厚 1.037 mm，外层铜厚各 35 µm。','另有矩形与随形两版裸板，均按信号区域外扩 10 mm。'])
finish()
page(3,'全量版   /   服务器工程','35 个宽带工程覆盖逐对传输和串扰','全端口、分对和串扰工程保留同一块 PCB 与三只连接器。按需要选择激励和观察端。')
pic('FullView_cut',35,132,464,350,cut['FullView'])
cap(264,500,'三维视图  ·  隐藏地平面和介质，显示信号铜与过孔')
block(520,152,'All128  ·  1 个全端口工程',['128 个单端口，可提取完整 S 参数矩阵，','分析差分反射、插损和差模转共模。'])
block(520,244,'Pair 01–32  ·  每对一个工程',['每条差分通道两端共 4 个单端口。','其余 124 处以 50 Ω 端接，保留相邻通道耦合。'])
block(520,337,'NEXT 与 FEXT  ·  2 个串扰工程',['近端串扰在激励同侧观察，远端在对侧观察。','可从 DSP 或连接器端激励，分别观察其余 31 对。'])
ln(520,414,920,414)
tx(520,441,'62.5 MHz – 56 GHz',21,blue,True)
tx(520,467,'插值扫频，输出步长 62.5 MHz。',12.5)
tx(520,490,'多频自适应点为 26.5625、28 和 56 GHz。',12.5)
tx(40,537,'另有 RX1 全板验证工程，采用相同几何与 4 个单端口，仅求解 1 GHz。宽带工程为服务器输入，尚未完成扫频。',11.5,gray)
finish()
page(4,'精简版   /   单对验证','RX1 保留了哪些回流路径','保留 J15、原五层地铜和介质。移除两只射频连接器、其余信号通道和负载，便于定位单对端口与连接问题。')
pic('SlimView_cut',33,144,310,213,cut['SlimView'])
tx(47,405,'RX1_Slim_56GHz.aedt',13,blue,True)
tx(47,429,'62.5 MHz 至 56 GHz，步长 62.5 MHz。',12,gray)
tx(47,451,'26.5625、28、56 GHz 多频自适应。',12,gray)
tx(47,473,'内置 Sdd 与 Scd 报告，检查传输与模式转换。',12,gray)
cap(184,359,'J15 与 RX1  ·  隐藏介质和地平面')
vias=rows('SlimRX1/via_selection.csv')
def point(x,y):return (368+(x-42)*8.8,472-y*8.8)
for v in vias:
 x,y=float(v['x_mm']),float(v['y_mm'])
 if x<41 or x>62 or y>36:continue
 if v['net']=='GND':circle(*point(x,y),1.45 if v['keep']=='True' else .8,blue if v['keep']=='True' else '#D7E2E5')
geo=json.loads((H/'SlimRX1/trace.geojson').read_text())
for ring in geo['coordinates']:
 coords=ring[0]
 if max(y for x,y in coords)<1 or max(x for x,y in coords)<56:continue
 path=c.beginPath();X,Y=point(*coords[0]);path.moveTo(X,h-Y)
 for xy in coords[1:]:
  X,Y=point(*xy);path.lineTo(X,h-Y)
 path.close();c.setFillColor(HexColor(orange));c.drawPath(path,fill=1,stroke=0)
for v in vias:
 if v['net'] in ('D1_RX1_OUT+','D1_RX1_OUT-'):circle(*point(float(v['x_mm']),float(v['y_mm'])),2.4,orange)
tx(476,152,'U5',11,ink,True);tx(378,417,'J15 地脚区域',10,ink,True)
ruler(377,466,44,'5 mm')
cap(450,502,'橙色为 RX1，青色为保留的地孔')
block(600,156,'4 个单端口  /  两个频段共用',['J15 端为 MCB_TX1N、MCB_TX1P。','DSP 端为 D2、D1，参考地球为 D3、C1。','每端两根线，单端 50 Ω，差分 100 Ω。'])
block(600,282,'4 个信号孔 + 374 个地孔',['保留距走线和端口 3 mm 内的地孔，','另保留距 J15 地脚 1.5 mm 内的地孔。','DSP 端含 2 颗信号球和 49 颗地球。'])
block(600,407,'RX1_Slim.aedt  /  1 GHz 单点',['RX1 路径没有串联 AC 电容。','相邻通道和端接已移除，串扰分析及','最终插损判断应使用全量版。'])
finish()
page(5,'接口细节   /   OSFP 与 BGA','从 J15 的模块侧到 DSP 球顶焊盘','RX1 信号通过加密连接器、PCB 走线与过孔，穿过焊球后到达封装侧端口。保留了 PCB 焊盘和焊球过渡。')
pic('OSFP_close',37,137,401,206,focus['OSFP_close'])
pic('OSFP_side',40,355,397,116,focus['OSFP_side'])
cap(240,499,'J15 三维视图与侧视图  ·  含厂商组件和模块侧测试板')
ln(459,140,459,512)
heading(493,157,'D2 与 D3 的球顶端口')
tx(493,181,'封装侧信号焊盘与地焊盘之间设置集总端口。',12,gray)
# Section through two truncated spheres. Coordinates are in millimetres relative to board top.
def xy(u,z):return 700+u*384,357-z*384
def box(u,z,a,b,color):
 x,y=xy(u,z+b);rect(x,y,a*384,b*384,color)
box(-.52,-.086,1.04,.051,'#D4E6DF')
for i,(u,lab,col) in enumerate([(-.25,'D3  地',blue),(.25,'D2  信号',orange)]):
 box(u-.16002,-.035,.32004,.035,col)
 box(u-.075,.2,.15,.025,col)
 path=c.beginPath()
 coords=[xy(u+side*math.sqrt(.15**2-(z/1000-.1)**2),z/1000) for side in [1,-1] for z in (range(201) if side==1 else range(200,-1,-1))]
 for j,(xx,yy) in enumerate(coords):(path.moveTo if j==0 else path.lineTo)(xx,h-yy)
 path.close();c.setFillColor(HexColor('#A7BCC6'));c.drawPath(path,fill=1,stroke=0)
 tx(700+u*384,248,lab,12,col,True,'center')
ln(*xy(-.175,.2125),*xy(.175,.2125),blue,2)
tx(700,265,'端口面',10,blue,True,'center')
tx(700,323,'0.20 mm',10,ink,True,'center')
tx(700,412,'U5 焊球截面示意  ·  板面 Z = 1.037 mm',11,gray,False,'center')
tx(493,451,'球径 0.30 mm、回流高度 0.20 mm 为建模假设。',12)
tx(493,476,'端口面位于 Z = 1.2495 mm，信号与参考地均经过锡球。',12)
tx(493,501,'未包含封装内部走线、芯片电路及有源增益。',12)
tx(40,536,'模块端口配对依据 PCB 极性与连接器几何位置推定，仍待 S 参数确认。',11,gray)
finish()
page(6,'独立连接器   /   已求解','射频连接器的 28 GHz 单点结果','独立 J20 模型保留同轴芯针、套筒、外壳和 PEEK 绝缘体，用于核对连接器本体的匹配、传输及通道间耦合。')
pic('RFView_iso',35,134,415,208,focus['RFView_iso'])
pic('RF_single',450,134,189,208,focus['RF_single'])
pic('RF_top',646,135,276,207,focus['RF_top'])
cap(242,362,'16 通道阵列  ·  32 个单端口')
cap(543,362,'单通道  ·  两端各 50 Ω')
cap(784,362,'阵列俯视图  ·  2 × 8')
ln(38,384,922,384)
rf=rows('J20_differential.csv');values=[float(r['Sdd21_dB']) for r in rf]
for x,a,b,d in [(40,'单通道 S21','−0.076 dB','第 4 轮最大 ΔS 为 0.006012'),(337,'8 对差分通道 Sdd21','%.4f 至 %.4f dB'%(min(values),max(values)),'阵列第 5 轮最大 ΔS 为 0.004737'),(672,'已导出的结果','S2P  /  S32P','频率仅有 28 GHz 一个采样点')]:
 tx(x,413,a,12,blue,True);tx(x,449,b,19,ink,True);tx(x,476,d,11.5,gray)
rect(38,503,884,37,pale)
tx(51,526,'结果只覆盖连接器内部两处参考截面之间的传输，不含装板焊盘及整条 PCB 链路，也不能用于宽带时域分析。',12)
finish()
c.save()
print(out)
