CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
:root{--navy:#10253c;--teal:#0d9488;--text:#172d40;--muted:#64788a;--line:#e5edf1;--bg:#f5f8fb}
html,body,[class*="css"],[data-testid="stApp"]{font-family:'DM Sans',sans-serif;color:var(--text)}
[data-testid="stAppViewContainer"],.stApp{background:var(--bg)}
[data-testid="stHeader"]{background:transparent}
.block-container{max-width:1370px;padding-top:1.5rem;padding-bottom:2.2rem}
h1,h2,h3{font-family:Manrope,sans-serif;letter-spacing:-.035em;color:var(--navy)}
h1{font-weight:800}h2,h3{font-weight:750}
p{line-height:1.65}
[data-testid="stSidebar"]{background:#10253c;border-right:0}
[data-testid="stSidebar"]>div:first-child{padding-top:20px}
[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3,[data-testid="stSidebar"] p,[data-testid="stSidebar"] small,[data-testid="stSidebar"] label,[data-testid="stSidebar"] span{color:#eaf5f7!important}
[data-testid="stSidebar"] [data-testid="stRadio"]>div{gap:4px}
[data-testid="stSidebar"] [data-testid="stRadio"] label{padding:9px 13px;border-radius:10px;transition:background .12s}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{background:#203c56}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){background:#1c6c72}
[data-testid="stSidebar"] [data-testid="stRadio"] label [data-testid="stMarkdownContainer"] p{font-weight:600}
[data-testid="stSidebar"] hr{border-color:#294157}
.brand-block{padding:10px 3px 22px}.brand-name{font-family:Manrope,sans-serif;font-size:29px;font-weight:800;letter-spacing:-1px;color:white}.brand-mark{background:#1aafa2;border-radius:12px;padding:8px 11px;margin-right:8px;color:white}.brand-sub{color:#a8c2cc;font-size:12px;margin-top:6px}
.sidebar-cap{font-size:11px;color:#8faebf;letter-spacing:.12em;text-transform:uppercase;font-weight:700;margin:12px 0}
.sidebar-status{background:#1a364e;border:1px solid #2c4e62;border-radius:12px;padding:14px;color:#e7f6f4;margin-top:12px;font-size:13px}
.sidebar-status span{color:#d9f2ee!important}.status-dot{display:inline-block;width:8px;height:8px;border-radius:100%;background:#24c6a8;margin-right:8px}.status-dot.off{background:#f2a16b}
.topline{display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 15px}.breadcrumbs{color:#6d8294;font-size:13px;font-weight:600}.top-pill{background:white;border:1px solid var(--line);border-radius:50px;padding:7px 13px;font-size:12px;color:#456779;font-weight:700}
.hero{background:linear-gradient(110deg,#13304c 0%,#0f5464 68%,#168a83 100%);border-radius:22px;padding:33px 38px;color:white;box-shadow:0 16px 35px rgba(15,57,82,.13);margin-bottom:23px;position:relative;overflow:hidden}.hero:after{content:'';position:absolute;border:1px solid rgba(255,255,255,.14);height:280px;width:280px;border-radius:50%;right:-65px;top:-140px}.hero:before{content:'';position:absolute;background:rgba(255,255,255,.045);height:150px;width:150px;border-radius:40px;transform:rotate(25deg);right:130px;bottom:-115px}.eyebrow{font-size:11px;font-weight:800;letter-spacing:.15em;text-transform:uppercase;color:#9eeddf;margin-bottom:12px}.hero h1{font-size:clamp(25px,3vw,39px);color:white!important;margin:0 0 11px;font-weight:800;max-width:700px;line-height:1.18}.hero p{color:#d8f0ed;font-size:14px;max-width:660px;margin:0}.section-title{font-size:20px;font-family:Manrope,sans-serif;font-weight:800;color:#142e43;margin:25px 0 14px}.section-sub{color:#6c8091;font-size:13px;margin-top:-10px;margin-bottom:18px}
.feature-card,.panel,.stat-card{background:white;border:1px solid var(--line);border-radius:17px;box-shadow:0 6px 22px rgba(22,55,75,.035)}.feature-card{padding:25px 23px;min-height:173px}.feature-card h3{font-family:Manrope,sans-serif;font-size:17px;font-weight:800;margin:13px 0 8px}.feature-card p{color:#718494;font-size:13px;line-height:1.6;margin:0}.feature-icon{display:inline-flex;align-items:center;justify-content:center;color:#0c837b;background:#e5f7f3;font-size:22px;border-radius:12px;height:43px;width:43px}.stat-card{padding:18px 20px;min-height:111px}.stat-value{font:800 26px Manrope,sans-serif;color:#173047;letter-spacing:-1px;margin:6px 0}.stat-label{color:#718697;font-size:12px;font-weight:700}.stat-foot{font-size:11px;color:#8395a3}.panel{padding:23px}.panel h3{font-size:17px;margin:0 0 9px}.panel p{color:#6b8191;font-size:13px;margin:0}.step-line{color:#547081;font-size:13px;line-height:2.3}.step-num{color:#0b8981;background:#e5f7f3;display:inline-flex;border-radius:50%;width:23px;height:23px;align-items:center;justify-content:center;margin-right:9px;font-weight:800;font-size:11px}.note-strip{background:#ebf7f4;border:1px solid #d0eae3;border-radius:12px;padding:14px 17px;color:#386e65;font-size:13px;line-height:1.5;margin:14px 0}.page-head{margin:15px 0 22px}.page-head h1{font-size:28px;margin:0 0 6px}.page-head p{margin:0;color:#6c8193;font-size:14px}.mini-label{color:#668295;font-size:12px;text-transform:uppercase;letter-spacing:.09em;font-weight:800}.footer-note{color:#8295a4;font-size:12px;text-align:center;padding:23px 0 8px}
.stButton>button{border-radius:11px;font-weight:700;min-height:42px;border:1px solid #dae6ec;transition:transform .1s,box-shadow .1s;background:white}.stButton>button:hover{border-color:#0d9488;color:#0b8179;transform:translateY(-1px)}.stButton>button[kind="primary"]{background:#0d9488!important;border-color:#0d9488!important;color:white!important;box-shadow:0 6px 12px rgba(13,148,136,.12)}.stButton>button[kind="primary"]:hover{background:#087b72!important}.stDownloadButton>button{border-radius:11px;font-weight:650}
[data-testid="stFileUploader"]{background:white;border:1px solid var(--line);border-radius:15px;padding:12px}[data-testid="stFileUploaderDropzone"]{border-radius:12px;background:#f5faf9;border:1.5px dashed #9ccdc6;padding:23px}
[data-testid="stChatMessage"]{border:1px solid #e4ecf1;background:white;border-radius:16px;padding:17px;margin-bottom:10px;box-shadow:0 3px 12px rgba(20,50,70,.02)}[data-testid="stChatInput"]{border-radius:14px;overflow:hidden;border:1px solid #dbe8e9}[data-testid="stMetric"]{background:#fff;border:1px solid var(--line);border-radius:13px;padding:12px 16px}[data-testid="stTabs"] button{font-weight:700}
[data-testid="stAlert"]{border-radius:12px}
@media(max-width:800px){.hero{padding:24px}.hero h1{font-size:26px}.block-container{padding-left:1rem;padding-right:1rem}.feature-card{min-height:auto}.topline{flex-wrap:wrap}}

/* Homepage: healthcare welcome + small robot */
.welcome-kicker{font-size:11px;font-weight:800;letter-spacing:.11em;color:#0f8c84;margin:28px 0 16px}
.welcome-dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:#19bfa2;margin-right:8px}
.home-title{font:800 clamp(28px,3.3vw,49px)/1.16 Manrope,sans-serif;letter-spacing:-.05em;color:#122a42;margin:10px 0 20px}
.home-title span{color:#0b998c}.home-description{font-size:16px;line-height:1.8;color:#607789;max-width:610px;margin:0 0 25px}
.home-trust{color:#78919d;font-size:12px;margin-top:17px}
.home-robot-card{height:262px;max-width:290px;margin:8px auto 2px;position:relative;overflow:hidden;background:linear-gradient(145deg,#e8f8f4,#d9eef0);border:1px solid #d5ebe9;border-radius:30px;text-align:center}
.orb{position:absolute;border-radius:50%;background:#fff9}.orb-a{width:125px;height:125px;right:-45px;top:-48px}.orb-b{width:90px;height:90px;left:-40px;bottom:15px}
.robot-mini{position:relative;width:94px;height:138px;margin:27px auto 0;filter:drop-shadow(0 11px 9px rgba(17,92,100,.14));animation:robot-bob 3.7s ease-in-out infinite}
.robot-head{position:absolute;left:6px;top:18px;width:82px;height:72px;border-radius:27px;background:#fff;border:5px solid #d4e8e9;box-shadow:inset 0 0 0 2px #fff}
.robot-head:before{content:'';position:absolute;inset:13px 9px 14px;border-radius:17px;background:#143e53}
.robot-antenna{position:absolute;left:44px;top:1px;width:6px;height:19px;border-radius:7px;background:#8eafb8}
.robot-antenna:before{content:'';position:absolute;left:-4px;top:-6px;width:14px;height:14px;background:#18bdaa;border-radius:50%}
.robot-eye{position:absolute;z-index:1;top:31px;width:11px;height:13px;background:#6de5d6;border-radius:50%;box-shadow:0 0 9px #4ddcbe}.robot-eye.left{left:22px}.robot-eye.right{right:22px}
.robot-smile{position:absolute;z-index:1;width:17px;height:8px;border-bottom:3px solid #6de5d6;border-radius:50%;left:28px;top:47px}
.robot-body{position:absolute;left:20px;top:87px;width:55px;height:46px;background:#f8ffff;border:4px solid #d1e6e6;border-radius:20px 20px 18px 18px}
.robot-heart{display:inline-block;margin-top:7px;color:#17b9a9;font-weight:800;font-size:19px}
.robot-arm{position:absolute;top:98px;width:12px;height:30px;background:#fff;border:3px solid #d1e6e6;border-radius:12px}.arm-left{left:5px;transform:rotate(21deg)}.arm-right{right:5px;transform:rotate(-28deg)}
.robot-greeting{position:relative;margin-top:-3px;font-weight:800;color:#215569;font-size:14px}.robot-greeting span{color:#11a996}.robot-greeting small{font-size:12px;font-weight:500;color:#608894}
.home-medical-note{font-size:12px;color:#728893;border-top:1px solid #e0e9ec;margin-top:24px;padding-top:14px}
@keyframes robot-bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}
/* Floating assistant uses Streamlit's native buttons and form, no external JavaScript. */
.st-key-floating_robot{position:fixed;bottom:25px;right:26px;z-index:99999;background:#fff;border:1px solid #d6e8e7;padding:10px 12px;border-radius:19px;box-shadow:0 12px 38px rgba(13,58,77,.18);width:174px}
.st-key-floating_robot .stButton>button{font-size:12px;min-height:36px}
.tiny-robot{width:43px;height:40px;position:relative;margin:1px auto 5px;border-radius:16px;border:4px solid #d4ebea;background:#1b4b5b;box-shadow:0 3px 9px #17576c2c}
.tiny-eye{position:relative;display:inline-block;width:7px;height:9px;border-radius:60%;background:#58e3d2;top:10px;margin:0 5px;box-shadow:0 0 6px #58e3d2}.tiny-antenna{position:absolute;left:16px;top:-14px;height:11px;width:4px;background:#7babae;border-radius:5px}.tiny-antenna:before{content:'';position:absolute;left:-3px;top:-5px;background:#19bca8;width:10px;height:10px;border-radius:50%}.tiny-mouth{position:absolute;bottom:5px;left:15px;width:11px;height:5px;border-bottom:2px solid #58e3d2;border-radius:60%}
.st-key-robot_chat_panel{position:fixed;right:25px;bottom:22px;z-index:99999;width:min(380px,calc(100vw - 35px));background:#fff;border:1px solid #d6e5e8;box-shadow:0 18px 60px rgba(20,47,60,.22);padding:16px 17px;border-radius:20px}
.st-key-robot_chat_panel [data-testid="stChatMessage"]{padding:9px;margin:5px 0;font-size:13px}
.st-key-robot_chat_panel .stForm{border:0;padding:0}
@media(max-width:680px){.st-key-floating_robot{right:10px;bottom:12px}.st-key-robot_chat_panel{right:8px;bottom:8px}.home-robot-card{max-width:220px;height:225px}.robot-mini{margin-top:15px}.home-description{font-size:14px}}

/* Hide notification player visually; voice controls remain visible under responses. */
.st-key-medivista_chime {height:0;max-height:0;overflow:hidden;position:absolute;width:1px;opacity:0;pointer-events:none;}
</style>
"""
