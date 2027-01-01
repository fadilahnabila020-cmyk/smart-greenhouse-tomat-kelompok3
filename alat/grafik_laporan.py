"""Membuat Gambar 9, 10, dan 11 di laporan dari data di folder data/. Jalankan analisis_e1.py lebih dulu."""
import csv, logging, pathlib
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
plt.rcParams.update({"font.family": ["Times New Roman", "Liberation Serif", "DejaVu Serif"], "font.size": 9})
P = pathlib.Path(__file__).resolve().parent.parent; D = P/"data"; KE = P/"gambar"; KE.mkdir(exist_ok=True)
# grafik hasil dari data
x=[]
for l in open(str(D)+"/e1_mentah.txt"):
    p=l.strip().split(",")
    if p[0]=="D" and p[1]=="1": x+= [int(v)/10 for v in p[3:]]
x=np.array(x); c=np.cumsum(np.r_[0,x]); i=np.arange(1,3601); j=np.maximum(0,i-10); m=(c[i]-c[j])/(i-j); t=np.arange(3600)/30
f,a=plt.subplots(figsize=(3.45,2.3)); a.plot(t,x,lw=.35,color="#aaa",label="Data mentah"); a.plot(t,m,lw=.9,color="#c0392b",label="Moving average"); a.axhline(40,ls="--",lw=.7,c="k"); a.axhline(60,ls="--",lw=.7,c="k"); a.set_ylim(15,95); a.set_xlabel("Waktu (menit)"); a.set_ylabel("Kelembapan tanah (%)"); a.legend(fontsize=7.5,ncol=2,loc="upper center",frameon=False); f.tight_layout(pad=.3); f.savefig(KE/"gambar_9_profil.png",dpi=300); plt.close()
r=list(csv.reader(open(str(D)+"/e1_hasil.csv")))[1:]; mu=[float(q[1]) for q in r]; sd=[float(q[2]) for q in r]
f,a=plt.subplots(figsize=(3.45,2.3)); a.bar(range(4),mu,yerr=sd,capsize=3,color=["#b0b0b0","#9ecae1","#a1c9a1","#3b7a57"],width=.65); a.set_xticks(range(4),["Ambang\ntunggal","Ambang\n+ filter","Hysteresis","Hysteresis\n+ filter"]); a.set_ylim(0,152)
for k in range(4): a.text(k,mu[k]+sd[k]+3,str(mu[k]).replace(".",","),ha="center",fontsize=8.5)
a.set_ylabel("Switching per jam"); f.tight_layout(pad=.3); f.savefig(KE/"gambar_10_switching.png",dpi=300); plt.close()
d=[];hl=[]
for k in("normal","gangguan"):
    for q in(0,1):
        z=list(csv.DictReader(open(str(D)+f"/e2_{k}_qos{q}.csv"))); v=[float(w["latensi_ms"])/1000 for w in z if w["latensi_ms"]]; d.append(v); hl.append(sum(not w["relay_bergerak"] for w in z))
f,a=plt.subplots(figsize=(3.45,2.5)); b=a.boxplot(d,tick_labels=["Normal\nQoS 0","Normal\nQoS 1","Gangguan\nQoS 0","Gangguan\nQoS 1"],patch_artist=True,medianprops={"color":"k"},widths=.55,flierprops={"markersize":3})
for k,p in enumerate(b["boxes"]): p.set_facecolor(["#9ecae1","#3b7a57"][k%2])
a.set_yscale("log"); a.set_yticks([.2,.5,1,2,5,10,20],["0,2","0,5","1","2","5","10","20"]); a.minorticks_off(); a.set_ylim(.13,60)
for k in range(4): a.text(k+1,34,f"hilang {hl[k]}/30",ha="center",fontsize=7.5)
a.set_ylabel("Latensi (detik, skala log)"); f.tight_layout(pad=.3); f.savefig(KE/"gambar_11_latensi.png",dpi=300)
print("Selesai, lihat folder gambar")
