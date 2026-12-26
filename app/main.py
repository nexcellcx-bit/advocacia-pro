"""ADVOCACIA PRO etapa 1 — IDEIA TECNOLOGIA.
Integrações judiciais/WhatsApp/bancárias só com credenciais oficiais, sem fingir.
IA jurídica gera rascunho local para revisão do advogado, sem inventar jurisprudência.
"""
import base64,hashlib,hmac,json,math,os,re,secrets,time
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from pathlib import Path
from cryptography.fernet import Fernet
from fastapi import FastAPI,Header,HTTPException,Request
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field
from sqlalchemy import Column,DateTime,Float,Integer,String,Text,create_engine,text
from sqlalchemy.orm import declarative_base,sessionmaker
BASE=Path(__file__).resolve().parent.parent;VERSAO="2.0.0"
DB=os.environ.get("DATABASE_URL",f"sqlite:///{BASE/'dados'/'advocacia.db'}")
for x in ("postgres://","postgresql://"):
 if DB.startswith(x):DB="postgresql+psycopg://"+DB[len(x):]
if DB.startswith("sqlite"):(BASE/"dados").mkdir(exist_ok=True)
SCHEMA=os.environ.get("DB_SCHEMA","advocacia_pro")
args={"options":f"-csearch_path={SCHEMA}"} if DB.startswith("postgresql") else {"check_same_thread":False}
engine=create_engine(DB,pool_pre_ping=True,connect_args=args);Session=sessionmaker(bind=engine);Base=declarative_base()
SECRET=os.environ.get("SECRET_KEY","dev-advocacia-pro");FERNET=Fernet(base64.urlsafe_b64encode(hashlib.sha256(SECRET.encode()).digest()))
MODULES={"processos","clientes","agenda","financeiro","documentos","modelos","atendimentos","publicacoes","movimentacoes","calculos","whatsapp","suporte"}
ROLES=["Administrador","Sócio","Advogado","Estagiário","Secretária","Financeiro","Cliente"]
INTEGRACOES=["DataJud","PJe","eproc","Projudi","e-SAJ","DJEN","Domicílio Judicial Eletrônico","Diários Oficiais","STF","STJ","WhatsApp Business","Mercado Pago","Banco/Asaas","Google Calendar","ICP-Brasil"]
def now():return datetime.now(timezone.utc)
def hp(p):
 s=secrets.token_hex(16);return s+"$"+hashlib.pbkdf2_hmac("sha256",p.encode(),s.encode(),120000).hex()
def cp(p,h):
 try:s,x=h.split("$");return hmac.compare_digest(x,hashlib.pbkdf2_hmac("sha256",p.encode(),s.encode(),120000).hex())
 except Exception:return False
class User(Base):
 __tablename__="users";permissions=Column(Text,default="");id=Column(Integer,primary_key=True);username=Column(String(160),unique=True);name=Column(String(160),default="");email=Column(String(160),default="");whatsapp=Column(String(30),default="");company=Column(String(160),default="");password_hash=Column(String(200));role=Column(String(30),default="Cliente");tenant_id=Column(Integer,default=0);theme=Column(String(30),default="");trial_expires_at=Column(DateTime(timezone=True));active=Column(Integer,default=1);created_at=Column(DateTime(timezone=True),default=now)
class Record(Base):
 __tablename__="records";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);module=Column(String(40),index=True);data=Column(Text,default="{}");created_at=Column(DateTime(timezone=True),default=now);updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class Integration(Base):
 __tablename__="integrations";id=Column(Integer,primary_key=True);tenant_id=Column(Integer);name=Column(String(80));identifier=Column(String(160),default="");credentials_enc=Column(Text,default="");status=Column(String(60),default="não conectado")
class Idea(Base):
 __tablename__="ideas";id=Column(Integer,primary_key=True);user_id=Column(Integer);tenant_id=Column(Integer);texto=Column(Text);status=Column(String(30),default="pendente");created_at=Column(DateTime(timezone=True),default=now)
class Chat(Base):
 __tablename__="chat";id=Column(Integer,primary_key=True);user_id=Column(Integer);sender=Column(String(20));texto=Column(Text);created_at=Column(DateTime(timezone=True),default=now)
if DB.startswith("postgresql"):
 with engine.begin() as c:c.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"'))
Base.metadata.create_all(engine)
with engine.begin() as c:
 try:c.execute(text("ALTER TABLE users ADD COLUMN permissions TEXT DEFAULT ''"))
 except Exception:pass
with Session() as s:
 if not s.query(User).filter_by(username="admin").first():s.add(User(username="admin",company="IDEIA TECNOLOGIA",password_hash=hp(os.environ.get("ADMIN_PASSWORD","admin123")),role="Administrador",tenant_id=0))
 s.commit()
app=FastAPI(title="ADVOCACIA PRO");attempts=defaultdict(list)
def _aware(dt):return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
def token(u):
 p={"sub":u.username,"exp":int(time.time())+30*86400};b=base64.urlsafe_b64encode(json.dumps(p).encode()).decode().rstrip("=");return b+"."+hmac.new(SECRET.encode(),b.encode(),hashlib.sha256).hexdigest()
def auth(h):
 if not h or not h.startswith("Bearer "):raise HTTPException(401,"Entre para continuar")
 try:b,sig=h[7:].split(".",1)
 except Exception:raise HTTPException(401,"Sessão inválida")
 if not hmac.compare_digest(sig,hmac.new(SECRET.encode(),b.encode(),hashlib.sha256).hexdigest()):raise HTTPException(401,"Sessão inválida")
 p=json.loads(base64.urlsafe_b64decode(b+"="*(-len(b)%4)))
 if p["exp"]<time.time():raise HTTPException(401,"Sessão expirada. Entre de novo.")
 with Session() as s:
  u=s.query(User).filter_by(username=p["sub"]).first()
  if not u or not u.active:raise HTTPException(403,"Acesso bloqueado. Fale com a IDEIA TECNOLOGIA.")
  return {"uid":u.id,"sub":u.username,"role":u.role,"tenant_id":u.tenant_id}
def tenant(p):return 0 if p["role"]=="Administrador" else p["tenant_id"]
def payload(u):
 exp=_aware(u.trial_expires_at) if u.trial_expires_at else None;demo=bool(exp and exp>now() and u.role!="Administrador")
 return {"token":token(u),"usuario":u.username,"nome":u.name or "","empresa":u.company,"role":u.role,"papel":u.role,"is_admin":u.role=="Administrador","tenant_id":u.tenant_id,"theme":u.theme or "","demo":demo,"dias_restantes":max(math.ceil((exp-now()).total_seconds()/86400),0) if demo else None,"versao":VERSAO}
class Login(BaseModel):username:str;password:str
class Cadastro(BaseModel):nome:str;empresa:str;email:str;whatsapp:str;senha:str;repita_senha:str;desejo:str=""
class RecordIn(BaseModel):data:dict
class IntegrationIn(BaseModel):name:str;identifier:str="";credentials:str=""
class IdeaIn(BaseModel):texto:str=Field(max_length=2000)
class ThemeIn(BaseModel):theme:str
class IaIn(BaseModel):tipo:str="minuta";assunto:str;fatos:str="";pedido:str=""
class UserIn(BaseModel):nome:str;email:str;senha:str;papel:str="Advogado"
@app.get("/health")
def health():return {"ok":True,"sistema":"ADVOCACIA PRO","versao":VERSAO}
@app.get("/")
def home():return FileResponse(BASE/"static/index.html")
@app.post("/api/login")
def login(b:Login,request:Request):
 ip=request.client.host if request.client else "?";agora=time.time();attempts[ip]=[t for t in attempts[ip] if agora-t<900]
 if len(attempts[ip])>=10:raise HTTPException(429,"Muitas tentativas. Aguarde 15 minutos.")
 with Session() as s:
  ident=b.username.strip().lower();u=s.query(User).filter((User.username==ident)|((User.email==ident)&(User.email!=""))).first() if ident else None
  if not u or not(cp(b.password,u.password_hash) or cp(b.password.strip(),u.password_hash)):
   attempts[ip].append(agora);raise HTTPException(401,"Usuário ou senha incorretos.")
  if not u.active:raise HTTPException(403,"Acesso bloqueado. Fale com a IDEIA TECNOLOGIA.")
  return payload(u)
@app.get("/api/me")
def me(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  d=payload(s.query(User).filter_by(username=p["sub"]).first());d.pop("token",None);return d
@app.post("/api/cadastro",status_code=201)
def cadastro(b:Cadastro,request:Request):
 ip=request.client.host if request.client else "?";agora=time.time();chave="cadastro:"+ip;attempts[chave]=[t for t in attempts[chave] if agora-t<3600]
 if len(attempts[chave])>=5:raise HTTPException(429,"Muitos cadastros deste aparelho. Aguarde 1 hora.")
 email=b.email.strip().lower()
 if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email):raise HTTPException(400,"Digite um e-mail válido.")
 whats=re.sub(r"\D","",b.whatsapp)
 if whats.startswith("55") and len(whats) in (12,13):whats=whats[2:]
 if len(whats) not in (10,11):raise HTTPException(400,"Digite o WhatsApp com DDD.")
 if not b.nome.strip() or not b.empresa.strip() or not b.desejo.strip():raise HTTPException(400,"Preencha nome, escritório e o que você deseja.")
 if b.senha!=b.repita_senha:raise HTTPException(400,"As senhas não conferem.")
 if len(b.senha)<8 or not any(c.isalpha() for c in b.senha) or not any(c.isdigit() for c in b.senha):raise HTTPException(400,"Senha com pelo menos 8 caracteres, letras e números.")
 with Session() as s:
  if s.query(User).filter((User.username==email)|(User.email==email)).first():raise HTTPException(409,"Este e-mail já tem cadastro. Toque em Entrar.")
  if s.query(User).filter_by(whatsapp=whats).first():raise HTTPException(409,"Este WhatsApp já tem cadastro. Toque em Entrar.")
  u=User(username=email,name=b.nome.strip(),email=email,whatsapp=whats,company=b.empresa.strip(),password_hash=hp(b.senha),role="Cliente",trial_expires_at=now()+timedelta(days=14))
  s.add(u);s.flush();u.tenant_id=u.id;s.add(Idea(user_id=u.id,tenant_id=u.id,texto=b.desejo.strip()));s.commit();attempts[chave].append(agora);return payload(u)
def rec(r):
 d=json.loads(r.data or "{}");d.update({"id":r.id,"module":r.module});return d
@app.get("/api/dashboard")
def dashboard(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  rows=s.query(Record).filter_by(tenant_id=tid).all();by={m:[rec(r) for r in rows if r.module==m] for m in MODULES}
  hoje=now().date().isoformat()
  prazos=[a for a in by["agenda"] if a.get("tipo")=="prazo" and str(a.get("data",""))>=hoje]
  receber=sum(float(f.get("valor") or 0) for f in by["financeiro"] if f.get("tipo")=="receber" and f.get("status")!="pago")
  return {"processos_ativos":len([x for x in by["processos"] if x.get("status")!="encerrado"]),"clientes":len(by["clientes"]),"prazos_proximos":sorted(prazos,key=lambda x:x.get("data",""))[:5],"audiencias":[a for a in by["agenda"] if a.get("tipo")=="audiência"][:5],"compromissos_hoje":[a for a in by["agenda"] if a.get("data")==hoje],"honorarios_receber":receber,"documentos":len(by["documentos"])}
@app.get("/api/registros/{module}")
def listar(module:str,authorization:str|None=Header(None)):
 if module not in MODULES:raise HTTPException(404,"Módulo não encontrado")
 p=auth(authorization)
 with Session() as s:return {"items":[rec(r) for r in s.query(Record).filter_by(tenant_id=tenant(p),module=module).order_by(Record.id.desc()).all()]}
@app.post("/api/registros/{module}",status_code=201)
def criar(module:str,b:RecordIn,authorization:str|None=Header(None)):
 if module not in MODULES:raise HTTPException(404,"Módulo não encontrado")
 p=auth(authorization);d=dict(b.data)
 if module=="processos":
  num=re.sub(r"\D","",str(d.get("numero_cnj","")))
  if num and len(num)!=20:raise HTTPException(400,"Número CNJ precisa ter 20 dígitos.")
  if num:d["numero_cnj"]=f"{num[:7]}-{num[7:9]}.{num[9:13]}.{num[13]}.{num[14:16]}.{num[16:]}"
 if module=="clientes":d.setdefault("portal_token",secrets.token_urlsafe(18))
 with Session() as s:
  r=Record(tenant_id=tenant(p),module=module,data=json.dumps(d,ensure_ascii=False));s.add(r);s.commit();return rec(r)
@app.patch("/api/registros/{module}/{rid}")
def editar(module:str,rid:int,b:RecordIn,authorization:str|None=Header(None)):
 if module not in MODULES:raise HTTPException(404,"Módulo não encontrado")
 p=auth(authorization)
 with Session() as s:
  r=s.query(Record).filter_by(id=rid,tenant_id=tenant(p),module=module).first()
  if not r:raise HTTPException(404,"Registro não encontrado")
  d=json.loads(r.data);d.update(b.data);r.data=json.dumps(d,ensure_ascii=False);s.commit();return rec(r)
@app.delete("/api/registros/{module}/{rid}")
def excluir(module:str,rid:int,authorization:str|None=Header(None)):
 if module not in MODULES:raise HTTPException(404,"Módulo não encontrado")
 p=auth(authorization)
 with Session() as s:
  r=s.query(Record).filter_by(id=rid,tenant_id=tenant(p),module=module).first()
  if not r:raise HTTPException(404,"Registro não encontrado")
  s.delete(r);s.commit();return {"ok":True}
@app.get("/portal/{portal_token}")
def portal(portal_token:str):
 with Session() as s:
  cli=None
  for r in s.query(Record).filter_by(module="clientes").all():
   if json.loads(r.data).get("portal_token")==portal_token:cli=r;break
  if not cli:raise HTTPException(404,"Link do portal inválido")
  nome=json.loads(cli.data).get("nome","Cliente")
  procs=[rec(r) for r in s.query(Record).filter_by(tenant_id=cli.tenant_id,module="processos").all() if json.loads(r.data).get("cliente")==nome]
  fins=[rec(r) for r in s.query(Record).filter_by(tenant_id=cli.tenant_id,module="financeiro").all() if json.loads(r.data).get("cliente")==nome]
  for x in procs+fins:x.pop("portal_token",None)
  return {"cliente":nome,"processos":procs,"honorarios":fins,"aviso":"Movimentações exibidas são as cadastradas pelo escritório; monitoramento automático depende de integração autorizada."}
@app.post("/api/ia/minuta")
def ia(b:IaIn,authorization:str|None=Header(None)):
 auth(authorization)
 texto=(f"RASCUNHO — REVISÃO OBRIGATÓRIA DO ADVOGADO RESPONSÁVEL\n\n{b.tipo.upper()}: {b.assunto}\n\n"
        f"Fatos informados:\n{b.fatos or '[completar]'}\n\nPedido:\n{b.pedido or '[completar]'}\n\n"
        "Fundamentação: [o advogado deve inserir legislação e jurisprudência conferidas em fontes oficiais — nada foi inventado aqui.]\n")
 return {"rascunho":texto,"aviso":"Rascunho local sem fonte externa. Não contém jurisprudência inventada; revise e fundamente antes de usar."}
@app.get("/api/integracoes")
def integracoes(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  rows={r.name:r for r in s.query(Integration).filter_by(tenant_id=tenant(p)).all()}
  return {"items":[{"name":n,"identifier":rows[n].identifier if n in rows else "","status":rows[n].status if n in rows else "não conectado","credenciais_salvas":bool(rows[n].credentials_enc) if n in rows else False} for n in INTEGRACOES]}
@app.put("/api/integracoes")
def salvar_int(b:IntegrationIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if b.name not in INTEGRACOES:raise HTTPException(400,"Integração inválida")
 with Session() as s:
  r=s.query(Integration).filter_by(tenant_id=tenant(p),name=b.name).first() or Integration(tenant_id=tenant(p),name=b.name)
  r.identifier=b.identifier
  if b.credentials:r.credentials_enc=FERNET.encrypt(b.credentials.encode()).decode()
  r.status="credenciais salvas — aguardando validação oficial" if (r.credentials_enc or b.identifier) else "não conectado"
  s.add(r);s.commit();return {"ok":True,"status":r.status,"aviso":"Nenhuma integração é fingida: só funciona após validação/contratação oficial."}
@app.get("/api/usuarios")
def usuarios(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  q=s.query(User) if p["role"]=="Administrador" else s.query(User).filter_by(tenant_id=p["tenant_id"])
  return {"items":[{"id":u.id,"nome":u.name,"email":u.email,"papel":u.role,"empresa":u.company,"ativo":bool(u.active)} for u in q.all()],"papeis":ROLES}
@app.post("/api/usuarios",status_code=201)
def criar_usuario(b:UserIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"] not in ("Administrador","Cliente","Advogado"):raise HTTPException(403,"Sem permissão para criar usuários.")
 if b.papel not in ROLES:raise HTTPException(400,"Papel inválido")
 email=b.email.strip().lower()
 with Session() as s:
  if s.query(User).filter_by(username=email).first():raise HTTPException(409,"E-mail já cadastrado")
  u=User(username=email,name=b.nome,email=email,password_hash=hp(b.senha),role=b.papel,tenant_id=tenant(p),company="")
  s.add(u);s.commit();return {"id":u.id,"nome":u.name,"papel":u.role}
@app.post("/api/tema")
def tema(b:ThemeIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  u=s.query(User).filter_by(id=p["uid"]).first();u.theme=b.theme;s.commit();return {"ok":True,"theme":b.theme}
def rafael(texto):
 t=texto.lower()
 if any(x in t for x in ("verde","azul","cor","tema")):
  cor="verde" if "verde" in t else "azul" if "azul" in t else "dourado"
  return (f"Feito! ✅ Tema {cor} aplicado só na sua conta.", "feito", cor)
 if any(x in t for x in ("erro","bug","não funciona","nao funciona","travou")):
  return ("Registrei como reparo de erro. 🔧 Erro/bug o Rafael repara automaticamente, sem autorização do administrador, e avisa aqui quando estiver reparado.","reparo",None)
 if any(x in t for x in ("processo","prazo","agenda","cliente","honorário","honorario","documento","portal","cnj","audiência","audiencia")):
  return ("Posso ajudar no sistema: cadastre o processo com número CNJ, acompanhe prazos na Agenda e honorários no Financeiro. Mudança de formulário/programação aguarda o administrador Renilson autorizar.","duvida",None)
 return ("Encaminhei ao administrador Renilson. Meu atendimento é só sistema, configuração e programação do ADVOCACIA PRO.","pendente",None)
@app.get("/api/minha-ideia")
def chat_list(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:return {"items":[{"sender":c.sender,"texto":c.texto,"criada_em":c.created_at.isoformat()} for c in s.query(Chat).filter_by(user_id=p["uid"]).order_by(Chat.id).all()]}
@app.post("/api/minha-ideia",status_code=201)
def chat_send(b:IdeaIn,authorization:str|None=Header(None)):
 p=auth(authorization);resp,status,cor=rafael(b.texto)
 with Session() as s:
  ideia=Idea(user_id=p["uid"],tenant_id=tenant(p),texto=b.texto,status=status);s.add(ideia)
  s.add(Chat(user_id=p["uid"],sender="cliente",texto=b.texto));s.add(Chat(user_id=p["uid"],sender="rafael",texto=resp))
  if cor:
   u=s.query(User).filter_by(id=p["uid"]).first();u.theme=cor
  s.commit();return {"resposta":resp,"status":status,"theme":cor}
@app.get("/api-admin/ideias")
def admin_ideias(authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"]!="Administrador":raise HTTPException(403,"Só o administrador.")
 with Session() as s:return {"items":[{"id":i.id,"texto":i.texto,"status":i.status} for i in s.query(Idea).order_by(Idea.id.desc()).all()]}

# ---- Etapa 2 ----
from fastapi.responses import PlainTextResponse
import csv,io
from datetime import date
class PrazoIn(BaseModel):inicio:str;dias:int=15;uteis:bool=True;feriados:list[str]=[]
class PermIn(BaseModel):user_id:int;permissoes:dict
@app.get("/site")
def site():return FileResponse(BASE/"static/index.html")
@app.get("/api/dashboard2")
def dashboard2(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p);hoje=date.today().isoformat()
 with Session() as s:
  rows=[rec(r) for r in s.query(Record).filter_by(tenant_id=tid).all()]
  by=lambda m:[x for x in rows if x["module"]==m]
  proc,fin,ag=by("processos"),by("financeiro"),by("agenda")
  areas={}
  for x in proc:areas[x.get("area") or "Sem área"]=areas.get(x.get("area") or "Sem área",0)+1
  return {"processos_ativos":len([x for x in proc if x.get("status") not in ("encerrado","arquivado")]),"encerrados":len([x for x in proc if x.get("status") in ("encerrado","arquivado")]),"clientes":len(by("clientes")),"atendimentos":len(by("atendimentos")),"publicacoes":len(by("publicacoes")),"movimentacoes":len(by("movimentacoes")),"areas":areas,
  "prazos_vencidos":[x for x in ag if x.get("tipo")=="prazo" and str(x.get("data",""))<hoje and x.get("status")!="concluído"],"prazos_proximos":sorted([x for x in ag if x.get("tipo")=="prazo" and str(x.get("data",""))>=hoje],key=lambda x:x.get("data",""))[:8],
  "audiencias":sorted([x for x in ag if x.get("tipo")=="audiência" and str(x.get("data",""))>=hoje],key=lambda x:x.get("data",""))[:8],"compromissos_hoje":[x for x in ag if x.get("data")==hoje],
  "recebido":sum(float(x.get("valor") or 0) for x in fin if x.get("tipo")=="receber" and x.get("status")=="pago"),"receber":sum(float(x.get("valor") or 0) for x in fin if x.get("tipo")=="receber" and x.get("status")!="pago"),"pagar":sum(float(x.get("valor") or 0) for x in fin if x.get("tipo")=="pagar" and x.get("status")!="pago"),
  "inadimplentes":[x for x in fin if x.get("tipo")=="receber" and x.get("status")!="pago" and str(x.get("vencimento",""))<hoje]}
@app.get("/api/busca")
def busca(q:str="",authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  rows=[rec(r) for r in s.query(Record).filter_by(tenant_id=tenant(p)).all()]
  return {"items":[x for x in rows if q.lower() in json.dumps(x,ensure_ascii=False).lower()][:50]}
@app.post("/api/calculadora-prazo")
def calc_prazo(b:PrazoIn,authorization:str|None=Header(None)):
 auth(authorization)
 try:d=date.fromisoformat(b.inicio)
 except Exception:raise HTTPException(400,"Data inicial inválida (AAAA-MM-DD).")
 feriados=set(b.feriados);restam=b.dias;memoria=[]
 while restam>0:
  d+=timedelta(days=1)
  if b.uteis and (d.weekday()>=5 or d.isoformat() in feriados):memoria.append(f"{d.isoformat()} pulado (fim de semana/feriado)");continue
  restam-=1;memoria.append(f"{d.isoformat()} contou, faltam {restam}")
 return {"vencimento":d.isoformat(),"memoria":memoria,"aviso":"Confira e aprove manualmente: feriados locais e suspensões devem ser informados/conferidos pelo advogado."}
@app.get("/api/relatorio.csv")
def relatorio(authorization:str|None=Header(None)):
 p=auth(authorization);out=io.StringIO();w=csv.writer(out,delimiter=";");w.writerow(["modulo","dados"])
 with Session() as s:
  for r in s.query(Record).filter_by(tenant_id=tenant(p)).all():w.writerow([r.module,r.data])
 return PlainTextResponse(out.getvalue(),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=advocacia-pro-relatorio.csv"})
@app.put("/api/permissoes")
def permissoes(b:PermIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"] not in ("Administrador","Sócio","Cliente"):raise HTTPException(403,"Sem permissão.")
 with Session() as s:
  u=s.query(User).filter_by(id=b.user_id).first()
  if not u or (p["role"]!="Administrador" and u.tenant_id!=p["tenant_id"]):raise HTTPException(404,"Usuário não encontrado")
  u.permissions=json.dumps(b.permissoes,ensure_ascii=False);s.commit();return {"ok":True}
