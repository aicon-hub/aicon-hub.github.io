#!/usr/bin/env python3
"""Create crawler-readable article cards without changing authored article text."""
from pathlib import Path
from html.parser import HTMLParser
from html import escape,unescape
import shutil,re,json,sys,base64,subprocess
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'_site'
# Template and example pages, matched by file name. A guide about a template is a
# real guide and keeps its share metadata and engagement block.
DRAFT_PAGES={'_template.html','article-template.html','welcome.html'}
APP_VERSION='1.5.1'
APK_URL='https://github.com/aicon-hub/aicon-hub.github.io/releases/download/v%s/AiCoN-%s.apk'%(APP_VERSION,APP_VERSION)
class Page(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.meta={};self.links={};self.in_h=False;self.h=[];self.in_p=False;self.ps=[];self.cur=[];self.article=False;self.image=''
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if t=='article':self.article=True
  if t=='meta':self.meta[a.get('property') or a.get('name')]=a.get('content','')
  if t=='link':self.links[a.get('rel')]=a.get('href','')
  if t=='h1':self.in_h=True
  if t=='p':self.in_p=True;self.cur=[]
  if t=='img' and 'cover' in a.get('class',''):self.image=a.get('src','')
 def handle_endtag(self,t):
  if t=='h1':self.in_h=False
  if t=='p' and self.in_p:self.ps.append(' '.join(''.join(self.cur).split()));self.in_p=False
 def handle_data(self,d):
  if self.in_h:self.h.append(d)
  if self.in_p:self.cur.append(d)
ABBREV={'rs','no','nos','dr','mr','mrs','ms','st','jr','sr','fig','approx','etc','vs','eg','ie','inc','ltd','co','govt','dept','univ','pvt'}
STOPWORDS={'and','or','but','with','for','to','of','in','on','at','by','from','as','the','a','an','that','which','who','its','their','his','her','our','is','are','was','were','be','been','into','than','about','per','under','over','after','before','when','where','how','what','why','not','no','if','so','also','plus','up','out','via','using','based','more','most','such','these','those','it'}
def short(s,n=220):
 s=' '.join(s.split()).rstrip('\u2026 ').strip()
 if len(s)<=n:return s
 cut=s[:n]
 ends=[]
 for m in re.finditer(r'[.!?](?=\s|$)',cut):
  j=m.end()
  while j<len(s) and s[j].isspace():j+=1
  nxt=s[j] if j<len(s) else ''
  word=cut[:m.start()].rsplit(' ',1)[-1].rstrip('.,;:()"\u2019').lower()
  if word in ABBREV or len(word)==1:continue
  if nxt=='' or nxt.isupper() or nxt in '"\u201c\u2018([\u2014\u2013':ends.append(m.end())
 if ends:return s[:ends[-1]].rstrip()
 w=cut.rsplit(' ',1)[0].rstrip(' ,;:-')
 for _ in range(4):
  last=w.rsplit(' ',1)[-1].strip('.,;:()"\u2019').lower()
  if last in STOPWORDS:w=w.rsplit(' ',1)[0].rstrip(' ,;:-')
  else:break
 return w.rstrip('.,;:!?-\u2013\u2014 ')
def setmeta(text,name,value):
 pat=r'<meta\b(?=[^>]*(?:name|property)\s*=\s*[\"\x27]'+re.escape(name)+r'[\"\x27])[^>]*>'
 text=re.sub(pat,'',text,flags=re.I);attr='property' if name.startswith('og:') else 'name';return text.replace('</head>','<meta '+attr+'="'+name+'" content="'+escape(value,quote=True)+'"/>\n</head>',1)
def transform(text,path):
 p=Page();p.feed(text)
 if not p.article or not p.h:return text,None
 h1m=re.search(r'<h1[^>]*>(.*?)</h1>',text,re.S)
 # Bilingual posts carry a second h1 in the Malayalam block; the title must be the first h1 only,
 # never both glued together.
 first_h1=' '.join(unescape(re.sub(r'<[^>]+>',' ',h1m.group(1))).split()) if h1m else ''
 title=p.meta.get('aicon:seo-title') or first_h1 or ' '.join(''.join(p.h).split());generic='AiCoN: your safe space for tech and AI.'
 desc=p.meta.get('og:description') or p.meta.get('description') or next((x for x in p.ps if x),title)
 if desc.startswith(generic):desc=next((x for x in p.ps if x),title)
 desc=short(desc);url=p.links.get('canonical') or 'https://aicon-hub.github.io/'+path
 image=p.meta.get('og:image')
 from urllib.parse import urljoin
 if not image and p.image:
  image=urljoin(url,p.image)
 if not image:
  # Share card: use the post's own first image. Never invent one for a post that has none.
  body=body_of(text) if 'body_of' in globals() else text
  for cand in re.finditer(r'<img\b[^>]*\bsrc=["\x27]([^"\x27]+)["\x27]',body,re.I):
   src=cand.group(1).strip()
   if not src or src.startswith(('data:','blob:')) or 'avatar' in src or 'app-icon' in src:continue
   image=urljoin(url,src); break
 t2=re.sub(r'\s*[|\u2013\u2014-]\s*AiCoN.*$','',title).strip()
 text=re.sub(r'<title>.*?</title>','<title>'+t2+' | AiCoN</title>',text,count=1,flags=re.S)
 for n,v in [('description',desc),('og:type','article'),('og:site_name','AiCoN'),('og:title',title),('og:description',desc),('og:url',url),('twitter:card','summary_large_image' if image else 'summary'),('twitter:title',title),('twitter:description',desc)]:text=setmeta(text,n,v)
 # article:published_time must follow the page's own structured datePublished, never the shell it was built on.
 ldp=re.search(r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2})"',text)
 if ldp:
  text=re.sub(r'<meta\b(?=[^>]*property\s*=\s*[\"\x27]article:published_time[\"\x27])[^>]*>','',text,flags=re.I)
  text=text.replace('</head>','<meta property="article:published_time" content="'+ldp.group(1)+'"/>\n</head>',1)
 if image:
  for n in ['og:image','twitter:image']:text=setmeta(text,n,image)
 if 'assets/2026/' not in text and 'assets/theme.js' not in text:text=text.replace('</head>','<script defer src="../assets/theme.js?v=20261227toc1"></script></head>',1)
 if 'assets/2026/' not in text and 'assets/theme.css' not in text:text=text.replace('</head>','<link rel="stylesheet" href="../assets/theme.css?v=20261008share1"/></head>',1)
 if path.startswith('posts/') and 'aicon-engage' not in text and not path.endswith(('index.html','about-aicon.html')) and Path(path).name not in DRAFT_PAGES:
  sn=engagement_snippet()
  if '<footer' in text:text=text.replace('<footer',sn+'<footer',1)
  else:text=text.replace('</body>',sn+'</body>',1)
 return text,dict(path=path,title=title,description=desc,url=url,image=image)
def engagement_snippet():
 return """
<div class="aicon-engage" id="aicon-engage">
<button type="button" class="aicon-like" id="aicon-like" aria-pressed="false" aria-label="Like this guide"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.6l-1-1a5.5 5.5 0 0 0-7.8 7.8l1 1L12 21.2l7.8-7.8 1-1a5.5 5.5 0 0 0 0-7.8z"/></svg> <span id="aicon-like-count"></span></button>
<a class="aicon-discuss" href="https://t.me/aiconictalks" target="_blank" rel="noopener">Discuss on Telegram</a>
</div>
<style>.aicon-engage{display:flex;gap:10px;align-items:center;margin:28px 0;flex-wrap:wrap}.aicon-like{display:inline-flex;align-items:center;gap:7px;padding:9px 16px;border-radius:999px;border:1px solid rgba(0,0,0,.15);background:#fff;color:#c2410c;font:inherit;cursor:pointer}.aicon-like[aria-pressed="true"]{background:#ea580c;border-color:#ea580c;color:#fff}.aicon-discuss{display:inline-flex;align-items:center;padding:9px 16px;border-radius:999px;background:#ea580c;color:#fff;text-decoration:none;font:inherit}.aicon-discuss:hover{background:#c2410c}@media (prefers-color-scheme:dark){.aicon-like{background:#181818;border-color:#333;color:#fb923c}.aicon-like[aria-pressed="true"]{background:#ea580c;color:#fff;border-color:#ea580c}}</style>
<script>(function(){var API="https://aicon-likes.aicon4tech.workers.dev";var slug=location.pathname.split("/").pop().replace(/\.html$/,"");if(!/^[a-z0-9][a-z0-9-]{0,119}$/.test(slug))return;var btn=document.getElementById("aicon-like"),out=document.getElementById("aicon-like-count");if(!btn||!out)return;var key="aicon-liked:"+slug,liked=false;try{liked=localStorage.getItem(key)==="1"}catch(e){}
function paint(n){out.textContent=n==null?"":String(n);btn.setAttribute("aria-pressed",liked?"true":"false")}
paint(null);
fetch(API+"/api/likes?slug="+encodeURIComponent(slug)).then(function(r){return r.json()}).then(function(j){paint(typeof j.count==="number"?j.count:0)}).catch(function(){});
btn.addEventListener("click",function(){var cur=parseInt(out.textContent||"0",10)||0;liked=!liked;try{localStorage.setItem(key,liked?"1":"0")}catch(e){}paint(Math.max(0,cur+(liked?1:-1)));
fetch(API+(liked?"/api/like":"/api/unlike"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({slug:slug})}).then(function(r){return r.json()}).then(function(j){if(typeof j.count==="number")paint(j.count)}).catch(function(){liked=!liked;try{localStorage.setItem(key,liked?"1":"0")}catch(e){}paint(cur)})});})();</script>
"""
def replace_inner(text, marker, inner):
 start=text.index(marker);a=text.index('>',start)+1;depth=1
 for m in re.finditer(r'</?div\b[^>]*>',text[a:]):
  depth+= -1 if m[0].startswith('</') else 1
  if depth==0:return text[:a]+inner+text[a+m.start():]
 raise ValueError(marker)
def render_funded():
 from datetime import datetime,timezone
 from zoneinfo import ZoneInfo
 from html import escape as esc
 ist=ZoneInfo('Asia/Kolkata');now=datetime.now(ist)
 page=OUT/'funded/index.html'
 if not page.exists():return
 data=json.loads((ROOT/'assets/funded-abroad.json').read_text())
 progs=data['programs']
 def parsedl(v):
  if not v:return None
  if 'T' in v:return datetime.fromisoformat(v.replace('Z','+00:00')).astimezone(ist)
  return datetime.fromisoformat(v+'T23:59:59').replace(tzinfo=ist)
 def box(t):
  if not t:return '<span class="date-box"><b>~</b><small>TBA</small></span>'
  return '<span class="date-box"><b>'+str(t.day)+'</b><small>'+t.strftime('%b').upper()+'</small></span>'
 def count(t,status):
  if not t:return 'Watch this space'
  ms=(t-now).total_seconds();days=int(ms//86400)+ (1 if ms%86400>0 else 0)
  if ms<=0:return 'Applications closed'
  return 'Closes today' if days<=1 else str(days)+' days left'
 typelabel={'study':'Study','teach':'Teach & work','research':'Research'}
 statuslabel={'open':'Open now','expected':'Expected soon','closed':'Closed this cycle'}
 far=datetime.max.replace(tzinfo=ist)
 rankmap={'open':0,'expected':1,'closed':2}
 decorated=[]
 for i,pr in enumerate(progs):
  t=parsedl(pr.get('deadline'));st=pr['status']
  if t and (t-now).total_seconds()<=0:st='closed'
  decorated.append((pr,t,st,i))
 decorated.sort(key=lambda x:(rankmap[x[2]],x[1] or far,x[3]))
 cards=[]
 for pr,t,st,i in decorated:
  attrs='data-status="'+st+'" data-type="'+pr['type']+'" data-country="'+esc(pr['country'])+'"'+((' data-deadline="'+pr['deadline']+'"') if pr.get('deadline') else '')
  c='<article class="ff-card" '+attrs+'>'
  c+='<div class="ff-top"><span class="ff-country">'+esc(pr['country'])+'</span><span class="ff-type">'+typelabel.get(pr['type'],pr['type'])+'</span><span class="ff-status ff-'+st+'">'+statuslabel[st]+'</span></div>'
  c+='<h3>'+esc(pr['name'])+'</h3>'
  c+='<p><b>Funding.</b> '+esc(pr['funding'])+'</p>'
  c+='<p><b>Who can apply.</b> '+esc(pr['eligibility'])+'</p>'
  c+='<div class="ff-deadline">'+box(t)+'<span class="ff-dl-text"><b class="ff-count">'+count(t,st)+'</b><small>'+esc(pr['deadlineLabel'])+'</small></span></div>'
  if pr.get('note'):c+='<p class="ff-note">'+esc(pr['note'])+'</p>'
  c+='<div class="ff-actions"><a class="button primary" href="'+esc(pr['url'])+'" rel="noopener">'+esc(pr.get('cta','Official page'))+'</a>'
  if pr.get('guide'):c+='<a class="ff-guide" href="../'+esc(pr['guide'])+'">Read the AiCoN guide</a>'
  c+='</div><small class="ff-verified">Checked on '+esc(pr['verified'])+' against the official page.</small></article>'
  cards.append(c)
 text=page.read_text()
 def swap(txt,marker,inner):
  open_m='<!--'+marker+'-->';close_m='<!--/'+marker+'-->'
  a=txt.index(open_m)+len(open_m);b=txt.index(close_m);return txt[:a]+inner+txt[b:]
 text=swap(text,'FF-CARDS','\n'.join(cards))
 open_n=sum(1 for _,_,s,_ in decorated if s=='open');exp_n=sum(1 for _,_,s,_ in decorated if s=='expected')
 upd=datetime.fromisoformat(data['updated']).strftime('%-d %B %Y')
 summary=('<div class="ff-stat"><b>'+str(len(progs))+'</b>programmes tracked</div>'
  '<div class="ff-stat"><b>'+str(open_n)+'</b>open now</div>'
  '<div class="ff-stat"><b>'+str(exp_n)+'</b>expected soon</div>'
  '<div class="ff-stat ff-stat--date"><b>'+upd+'</b>last full refresh (per-card check dates below)</div>')
 text=swap(text,'FF-SUMMARY',summary)
 ne='\n'.join('<li><b>'+esc(x['name'])+'.</b> '+esc(x['why'])+'</li>' for x in data.get('notEligible',[]))
 text=swap(text,'FF-NOTELIGIBLE',ne)
 page.write_text(text)


def stamp_card_dates():
 """Put the publish date on every listing card that lacks one.

 A post-card carries media, chip, title and summary but no date line, so the
 library shows dates on older guide-cards and none on the newest cards. The date
 comes from the linked guide's own article:published_time, which is the publish
 date, not a date inside the artwork or the alt text.
 """
 MON=['January','February','March','April','May','June','July','August','September','October','November','December']
 idx=OUT/'posts'/'index.html'
 text=idx.read_text()
 def fix(m):
  art=m.group(0)
  if '<small' in art:return art
  hm=re.search(r'class="card-link"\s+href=["\x27]([^"\x27]+)["\x27]',art)
  if not hm:return art
  page=OUT/'posts'/hm.group(1).split('/')[-1]
  if not page.exists():return art
  dm=re.search(r'<meta property="article:published_time" content="(\d{4})-(\d{2})-(\d{2})',page.read_text(encoding='utf-8'))
  if not dm:return art
  label='%d %s %s'%(int(dm.group(3)),MON[int(dm.group(2))-1],dm.group(1))
  return art.replace('</span>','</span><div class="guide-meta"><small>'+label+'</small></div>',1)
 out=re.sub(r'<article class="post-card">.*?</article>',fix,text,flags=re.S)
 if out!=text:idx.write_text(out)

def refresh_home():
 from datetime import datetime
 from zoneinfo import ZoneInfo
 from html import escape as esc
 today=datetime.now(ZoneInfo('Asia/Kolkata')).date().isoformat()
 now_iso=datetime.now(ZoneInfo('Asia/Kolkata')).isoformat(timespec='minutes')
 index=(OUT/'posts/index.html').read_text();rows=[];dates=[];events=[]
 _ul=re.search(r'<ul\b[^>]*class=["\x27]posts["\x27][^>]*>(.*?)</ul>',index,re.S)
 items=re.findall(r'<li\b[^>]*>.*?</li>',_ul[1],re.S) if _ul else []
 fmt='li'
 if not items:items,fmt=re.findall(r'<article\b[^>]*class="(?:guide-card|post-card)"[^>]*>.*?</article>',index,re.S),'card'
 for li in items:
  if fmt=='li':
   am=re.search(r'<a\b[^>]*href=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>',li,re.S)
   if not am:continue
   title=unescape(re.sub('<[^>]+>','',am[2]));fname=am[1]
   tagm=re.search(r'<small[^>]*class=["\x27]tag["\x27][^>]*>(.*?)</small>',li,re.S)
   tag=unescape(re.sub('<[^>]+>','',tagm[1])) if tagm else 'GUIDE'
   smalls=re.findall(r'<small\b[^>]*>(.*?)</small>',li,re.S);summary=unescape(re.sub('<[^>]+>','',smalls[-1])) if smalls else ''
   date,_,desc=summary.partition(' | ')
   dlm=re.search(r'data-deadlines=(["\x27])(.*?)\1',li,re.S)
  elif 'class="post-card"' in li:
   # Newer listing card: media, chip, h3 and p, no date line and no data-deadlines.
   # The published date comes from the guide itself, and its aicon-deadlines JSON
   # is read below exactly as for the older card, so its deadline still reaches the panel.
   am=re.search(r'class="card-link"\s+href=["\x27]([^"\x27]+)["\x27]',li,re.S)
   if not am:continue
   fname=am[1].split('/')[-1];href='posts/'+fname
   h3=re.search(r'<h3[^>]*>(.*?)</h3>',li,re.S)
   if not h3:continue
   title=unescape(re.sub('<[^>]+>','',h3[1])).strip()
   tagm=re.search(r'<span[^>]*class=["\x27]chip["\x27][^>]*>(.*?)</span>',li,re.S)
   tag=unescape(re.sub('<[^>]+>','',tagm[1])) if tagm else 'GUIDE'
   pm=re.search(r'</h3>\s*<p[^>]*>(.*?)</p>',li,re.S)
   desc=unescape(re.sub('<[^>]+>','',pm[1])).strip() if pm else ''
   date=''
   gp=Path('posts')/fname
   if gp.exists():
    dm=re.search(r'<meta property="article:published_time" content="([^"]+)"',gp.read_text(encoding='utf-8'))
    if dm: date=dm.group(1)
   dlm=re.search(r'data-deadlines=(["\x27])(.*?)\1',li,re.S)
  else:
   am=re.search(r'<h3><a\b[^>]*href=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>',li,re.S)
   if not am:continue
   title=unescape(re.sub('<[^>]+>','',am[2]));fname=am[1].split('/')[-1]
   tagm=re.search(r'<span[^>]*class=["\x27]tag["\x27][^>]*>(.*?)</span>',li,re.S)
   tag=unescape(re.sub('<[^>]+>','',tagm[1])) if tagm else 'GUIDE'
   dtm=re.search(r'<small[^>]*>([^<]+)</small>',li,re.S)
   date=unescape(dtm[1]).strip() if dtm else ''
   pm=re.search(r'</h3>\s*<p[^>]*>(.*?)</p>',li,re.S)
   desc=unescape(re.sub('<[^>]+>','',pm[1])).strip() if pm else ''
   dlm=re.search(r'data-deadlines=(["\x27])(.*?)\1',li,re.S)
  med=re.search(r'<a\b[^>]*class="guide-media[^"]*"[^>]*>.*?</a>',li,re.S) if fmt=='card' else None
  media=''
  if med:
   media=med[0].replace('href="../posts/','href="posts/').replace('src="../assets/','src="assets/')
   media=re.sub(r'href="([^"/:]+\.html)"',r'href="posts/\1"',media)
  elif fmt=='card' and 'class="post-card"' in li:
   im=re.search(r'<img\b[^>]*>',li,re.S)
   if im:
    img=im[0].replace('src="/assets/','src="assets/').replace('src="../assets/','src="assets/')
    media='<a class="guide-media" href="'+href+'">'+img+'</a>'
  # These two assets are AiCoN editorial explainers, not official cover art.
  if any(name in media for name in ('eat-right-2026-explainer.png','kile-talent-2026-explainer.png')):media=''
  href='posts/'+fname;row=dict(title=title,href=href,tag=tag,date=date,description=desc,media=media);rows.append(row)
  if re.search('hackathon|contest|challenge|events|fest',tag,re.I):events.append(row)
  guide=OUT/'posts'/fname
  gm=re.search(r'<script\b[^>]*id=["\x27]aicon-deadlines["\x27][^>]*>(.*?)</script>',guide.read_text(),re.S) if guide.exists() else None
  if gm or dlm:
   try:
    for dt in json.loads(gm[1] if gm else unescape(dlm[2])):
     label=dt.get('label','Listed deadline').replace('closes23:45IST','closes 23:45 IST').replace('SFIC institution submission','Seva First institution submission')
     # Closing soon shows only what the reader has to act on. A release date and an
     # institution-side step are not applicant deadlines, and an entry whose time has
     # passed today is already gone.
     if dt.get('kind','applicant')!='applicant':continue
     if dt.get('date','')<today:continue
     if len(dt.get('date',''))>10 and dt['date']<now_iso:continue
     dates.append(dict(date=dt['date'],label=label,title=title,href=href,kind='applicant'))
   except (ValueError,KeyError):pass
 dates.sort(key=lambda x:(x['date'],x['title']))
 # Six is the floor. Anything closing within three days shows on top of that, so a
 # deadline three days out is never pushed off the panel by a crowd of later ones.
 _limit=datetime.fromisoformat(today).date().toordinal()+3
 _inside=sum(1 for x in dates if datetime.fromisoformat(x['date'][:10]).date().toordinal()<=_limit)
 dates=dates[:max(6,_inside)]
 home=(OUT/'index.html').read_text()
 if 'assets/2026/' in home:
  cards=''.join('<article class="guide-card">'+x.get('media','')+'<div class="guide-body"><div class="guide-meta"><span class="tag">'+esc(x['tag'])+'</span><small>'+esc(x['date'])+'</small></div><h3><a href="'+esc(x['href'])+'">'+esc(x['title'])+'</a></h3><p>'+esc(x['description'])+'</p><a class="read-link" href="'+esc(x['href'])+'">Read guide</a></div></article>' for x in rows[:6])
  home=replace_inner(home,'<div class="guide-grid"',cards)
  if 'id="home-feature"' in home and rows:
   feature=re.search(r'<article class="guide-card">.*?</article>',cards,re.S)
   if feature:home=home.replace('<div id="home-feature"></div>','<div id="home-feature">'+feature[0]+'</div>',1)
  home=re.sub(r'View all \d+ guides','View all '+str(len(rows))+' guides',home)
  deadlines=''
  for x in dates:
   day=x['date'][8:10];month=datetime.fromisoformat(x['date'][:10]).strftime('%b').upper()
   deadlines+='<a class="dl-card" data-date="'+x['date'][:10]+'" href="'+esc(x['href'])+'"><span class="dl-date"><b>'+str(int(day))+'</b><small>'+month+'</small></span><span class="dl-info"><strong>'+esc(x['title'])+'</strong><small>'+esc(x['label'])+': '+day+' '+month+' '+x['date'][:4]+'</small><span class="dl-badge"></span></span></a>'
  home=re.sub(r'<a class="dl-card"[^>]*>.*?</a>','',home,flags=re.S)
  home=home.replace('<div class="dl-row">','<div class="dl-row">'+deadlines,1)
  eventcards=''.join('<a class="event-card" href="'+esc(x['href'])+'"><span class="tag">'+esc(x['tag'])+'</span><h3>'+esc(x['title'])+'</h3><p>'+esc(x['date']+' | '+x['description'])+'</p></a>' for x in events[:4])
  home=replace_inner(home,'<div class="events-grid"',eventcards)
  (OUT/'assets/2026/deadlines-data.json').write_text(json.dumps(dates,ensure_ascii=False))
 else:
  cards=''.join('<article class="guide-card"><div class="guide-meta"><span>'+esc(x['tag'])+'</span><small>'+esc(x['date'])+'</small></div><h3><a href="'+esc(x['href'])+'">'+esc(x['title'])+'</a></h3><p>'+esc(x['description'])+'</p><a class="read-link" href="'+esc(x['href'])+'">Read guide →</a></article>' for x in rows[:6])
  home=replace_inner(home,'<div class="latest-grid"',cards)
  home=re.sub(r'Browse all \d+ guides on this page','Browse all '+str(len(rows))+' guides',home)
  home=re.sub(r'(<details class="archive">.*?)<ul class="posts">.*?</ul>',lambda m:m[1]+'<p><a href="posts/index.html">Open the full guide library →</a></p>',home,flags=re.S)
  deadlines=''
  for x in dates:
   day=x['date'][8:10];month=datetime.fromisoformat(x['date'][:10]).strftime('%b').upper()
   days=(datetime.fromisoformat(x['date'][:10]).date()-datetime.fromisoformat(today).date()).days
   badge='Closes today' if days==0 else ('1 day left' if days==1 else str(days)+' days left')
   urgency=' days-left--today' if days==0 else (' days-left--soon' if days<=2 else '')
   deadlines+='<a class="deadline" data-date="'+x['date']+'" href="'+esc(x['href'])+'"><span class="date-box"><b>'+str(int(day))+'</b><small>'+month+'</small></span><span class="deadline-info"><strong>'+esc(x['title'])+'</strong><small>'+esc(x['label'])+': '+day+' '+month+' '+x['date'][:4]+'</small><span class="deadline-tags"><b class="days-left'+urgency+'">'+badge+'</b><span class="deadline-action">How to apply →</span></span></span></a>'
  home=re.sub(r'<a class="deadline"[^>]*>.*?</a>','',home,flags=re.S)
  home=home.replace('<a class="panel-end"',deadlines+'<a class="panel-end"',1)
  eventcards=''.join('<a class="event-guide" href="'+esc(x['href'])+'"><span class="event-tag">'+esc(x['tag'])+'</span><h3>'+esc(x['title'])+'</h3><p>'+esc(x['date']+' | '+x['description'])+'</p></a>' for x in events[:4])
  home=replace_inner(home,'<div class="events-grid" id="events-list"',eventcards)
 (OUT/'index.html').write_text(home)
 (OUT/'assets/deadlines-data.json').write_text(json.dumps(dates,ensure_ascii=False))

def first_commit_date(rel):
 """The day a page first entered the repository: evidence of when it went live.

 A page with no datePublished is not stamped with the build date. Its first
 commit is used instead; a page with neither is left out of the feed and named.
 """
 try:
  out=subprocess.run(['git','log','--root','--diff-filter=A','--format=%ad','--date=short','--',rel],cwd=ROOT,capture_output=True,text=True,timeout=30)
 except (OSError,subprocess.SubprocessError):
  return ''
 dates=[x for x in out.stdout.split() if re.match(r'\d{4}-\d{2}-\d{2}$',x)]
 return dates[-1] if dates else ''

def share_image_fallback(site):
 # A guide with no share image shows a blank card in a forward. remote_media.py strips an
 # SVG og:image and re-adds one only when it finds a suitable picture, so a page with no
 # figure capture is left with none. Give it its own card panel instead.
 import re as _re
 index=(site/'posts/index.html').read_text()
 cards={}
 for block in index.split('<article class="post-card"')[1:]:
  href=_re.search(r'href="(?:https://aicon-hub\.github\.io)?/posts/([^"]+)\.html"', block)
  img=_re.search(r'<img[^>]*src="([^"]+)"', block)
  if not href or not img:continue
  slug,src=href.group(1),img.group(1)
  if src.lower().split('?')[0].endswith('.svg'):continue
  cards.setdefault(slug,src)
 n=0
 for page in sorted((site/'posts').glob('*.html')):
  if page.name in ('index.html','about-aicon.html') or page.name in DRAFT_PAGES:continue
  text=page.read_text()
  if 'property="og:image"' in text:continue
  src=cards.get(page.stem)
  if not src:
   # No raster card image either: rasterise the page's own share artwork so the
   # preview is a picture every crawler and chat app will render.
   svg=ROOT/'assets/og'/(page.stem+'.svg')
   if svg.exists():
    (site/'assets/og').mkdir(parents=True,exist_ok=True)
    png=site/'assets/og'/(page.stem+'.png')
    try:
     import cairosvg
     cairosvg.svg2png(url=str(svg),write_to=str(png),output_width=1200,output_height=630)
     src='/assets/og/'+png.name
    except Exception as e:
     print('share image rasterise failed',page.stem,e)
   if not src:continue
  url=src if src.startswith('http') else 'https://aicon-hub.github.io'+src
  for name in ['og:image','twitter:image']:
   text=_re.sub(r'<meta\b(?=[^>]*(?:name|property)=["\']'+name+r'["\'])[^>]*>','',text,flags=_re.I)
   text=text.replace('</head>','<meta '+('property' if name=='og:image' else 'name')+'="'+name+'" content="'+url+'"/></head>',1)
  text=_re.sub(r'<meta\b(?=[^>]*(?:name|property)=["\']twitter:card["\'])[^>]*>','',text,flags=_re.I)
  text=text.replace('</head>','<meta name="twitter:card" content="summary_large_image"/></head>',1)
  page.write_text(text);n+=1
 print('share image fallback:',n,'pages')
 return n

def seo_pass():
 import json,re
 from datetime import date
 base='https://aicon-hub.github.io/'
 title='AiCoN'
 desc='Plain-language, source-checked guides to AI tools, apps, digital safety, scholarships, government services and student events for readers in Kerala and across India.'
 ld=json.dumps([{"@context":"https://schema.org","@type":"Organization","name":"AiCoN","url":base,"logo":base+"assets/aicon-icon.svg","sameAs":["https://whatsapp.com/channel/0029VawGIGTD38CRJde0fl1c","https://t.me/AiCoN4tech"],"email":"aicon4tech@gmail.com"},{"@context":"https://schema.org","@type":"WebSite","name":"AiCoN","url":base,"inLanguage":"en-IN","potentialAction":{"@type":"SearchAction","target":base+"posts/index.html?q={search_term_string}","query-input":"required name=search_term_string"}}],ensure_ascii=False)
 page=OUT/'index.html';t=page.read_text()
 t=re.sub(r'<title>.*?</title>','<title>'+title+'</title>',t,count=1,flags=re.S)
 t=setmeta(t,'description',desc)
 for n,v in [('og:type','website'),('og:site_name','AiCoN'),('og:title',title),('og:description',desc),('og:url',base),('twitter:card','summary'),('twitter:title',title),('twitter:description',desc)]:t=setmeta(t,n,v)
 if 'rel="canonical"' not in t:t=t.replace('</head>','<link rel="canonical" href="'+base+'"/></head>',1)
 if 'application/rss+xml' not in t:t=t.replace('</head>','<link rel="alternate" type="application/rss+xml" title="AiCoN guides" href="'+base+'feed.xml"/></head>',1)
 if 'application/ld+json' not in t:t=t.replace('</head>','<script type="application/ld+json">'+ld+'</script></head>',1)
 t=t.replace('<a href="#posts">Latest guides</a><a href="#checks">How we check</a>','<a href="#posts">Latest guides</a><a href="#checks">How we check</a><a href="posts/about-aicon.html">About</a><a href="#contact">Contact</a>',1)
 page.write_text(t)
 # sitemap: every built page
 urls=[base,base+'posts/',base+'funded/',base+'authors/',base+'write/']+[base+'authors/'+f.name for f in sorted((OUT/'authors').glob('*.html')) if f.name!='index.html']+[base+'posts/'+f.name for f in sorted((OUT/'posts').glob('*.html')) if f.name!='index.html' and 'http-equiv="refresh"' not in f.read_text()]+[base+'ml/posts/'+f.name for f in sorted((OUT/'ml/posts').glob('*.html'))]
 today=date.today().isoformat()
 from xml.etree import ElementTree as ET
 ns={'s':'http://www.sitemaps.org/schemas/sitemap/0.9'}
 source_dates={u.findtext('s:loc',namespaces=ns):u.findtext('s:lastmod',namespaces=ns) for u in ET.parse(ROOT/'sitemap.xml').getroot()}
 def sitemap_date(u):
  page=OUT/u.removeprefix(base)
  if page.is_file():
   modified=re.search(r'"dateModified"\s*:\s*"(\d{4}-\d{2}-\d{2})',page.read_text())
   if modified:return modified.group(1)
  return source_dates.get(u)
 def sitemap_entry(u):
  modified=sitemap_date(u)
  return '<url><loc>'+u+'</loc>'+('<lastmod>'+modified+'</lastmod>' if modified else '')+'</url>'
 (OUT/'sitemap.xml').write_text('<?xml version="1.0" encoding="utf-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+'\n'.join(sitemap_entry(u) for u in dict.fromkeys(urls))+'\n</urlset>\n')
 # RSS feed: latest 30 guides
 from xml.sax.saxutils import escape as xesc
 from email.utils import format_datetime
 from datetime import datetime
 items=[];undated=[]
 for f in sorted((OUT/'posts').glob('*.html')):
  if f.name in ('index.html','about-aicon.html') or f.name in DRAFT_PAGES:continue
  txt=f.read_text()
  if 'http-equiv="refresh"' in txt:continue
  mt=re.search(r'<title>(.*?)</title>',txt,re.S);md=re.search(r'"datePublished"\s*:\s*"([^"]+)"',txt)
  mdesc=re.search(r'<meta name="description" content="([^"]*)"',txt)
  if not mt:continue
  stamp=md[1] if md else first_commit_date('posts/'+f.name)
  if not stamp:
   undated.append(f.name);continue
  items.append((stamp,' '.join(mt[1].split()),base+'posts/'+f.name,mdesc[1] if mdesc else '',f.name))
 # Day, then the time when the page gives one, then the file name. This is the same key
 # scripts/verify_site.py checks the newest 30 against, so the two cannot disagree. Reading
 # only the day made a page stamped 2026-12-31T09:30:00+05:30 tie with one stamped 2026-12-31
 # and fall to the file name, which refused a correct build on 2 January 2027. A page with a
 # date and no time sorts at midnight that day.
 def stamp_key(stamp):
  s=(stamp or '').strip()
  if len(s)>=19 and s[10] in 'T ':return s[:10]+' '+s[11:19]
  return s[:10]+' 00:00:00'
 items.sort(key=lambda it:(stamp_key(it[0]),it[4]),reverse=True)
 rss=['<?xml version="1.0" encoding="UTF-8"?>','<rss version="2.0"><channel>','<title>AiCoN</title>','<link>'+base+'</link>','<description>Plain-language, source-checked guides to tech, AI tools, scholarships and opportunities.</description>']
 for d,t2,u2,desc2,_name in items[:30]:
  try:pd=format_datetime(datetime.fromisoformat(d))
  except (ValueError,NameError):pd=format_datetime(datetime.now())
  rss.append('<item><title>'+xesc(t2)+'</title><link>'+xesc(u2)+'</link><guid>'+xesc(u2)+'</guid><pubDate>'+pd+'</pubDate><description>'+xesc(desc2)+'</description></item>')
 rss.append('</channel></rss>')
 (OUT/'feed.xml').write_text('\n'.join(rss))
 if undated:
  print('Feed: %d page(s) left out, no datePublished and no repository date: %s'%(len(undated),', '.join(sorted(undated)[:10])))

def write_llms():
 base='https://aicon-hub.github.io/'
 n=len([f for f in (OUT/'posts').glob('*.html') if f.name not in ('index.html','about-aicon.html') and f.name not in DRAFT_PAGES])
 lines=['# AiCoN','',
 '> AiCoN is a source-checked guide site for readers in Kerala and across India: verified tech and AI tool guides, scholarship and government service guides, and student events. It was founded by Muhammed Salman CC, runs without ads or affiliate links, and is published at '+base+'.','',
 '## Key sections','',
 '- [Guides index]('+base+'posts/): every guide on the site, each a plain-language article',
 '- [Funded abroad]('+base+'funded/): funded study and opportunity listings abroad',
 '- [About AiCoN]('+base+'posts/about-aicon.html): what AiCoN is and how it works',
 '- [Sitemap]('+base+'sitemap.xml): every page on the site','',
 '## How content is verified','',
 '- Tools, apps and links are checked against official sources before they are shared.',
 '- Scholarship, government and event details come from the organiser or government site.',
 '- No referral or affiliate links.','',
 '## Contact','',
 '- Email: aicon4tech@gmail.com',
 '- WhatsApp channel: https://whatsapp.com/channel/0029VawGIGTD38CRJde0fl1c',
 '- Telegram: https://t.me/AiCoN4tech','']
 (OUT/'llms.txt').write_text('\n'.join(lines),encoding='utf-8')

def preserve_search_console_verification():
 # Google rechecks ownership. Retain this permanent root file in every Pages artifact.
 name='google5c239e66451d43a6.html'
 expected='google-site-verification: '+name+'\n'
 source=ROOT/name
 if source.read_text(encoding='utf-8')!=expected:
  raise ValueError('Search Console verification file is missing or changed')
 shutil.copy2(source,OUT/name)
 if (OUT/name).read_bytes()!=source.read_bytes():
  raise ValueError('Search Console verification file was not preserved')

def audit_description_fragments():
 "Flag authored description tags that were cut mid-sentence and closed with a full stop."
 import html as _html
 bad=[]
 for f in sorted((ROOT/'posts').glob('*.html')):
  try:s=f.read_text(encoding='utf-8')
  except Exception:continue
  m=re.search(r'<meta (?:name="description" content="([^"]*)"|content="([^"]*)" name="description")',s)
  if not m:continue
  d=_html.unescape(m.group(1) or m.group(2)).strip()
  if not d.endswith('.'):continue
  core=d[:-1].strip()
  if not core:continue
  if re.search(re.escape(core)+r'\s+[a-z][^.<]{0,15}',s):
   bad.append(f.name)
 if bad:
  print('Description audit: %d authored description(s) look cut mid-sentence:'%len(bad))
  for b in bad[:20]:print('  ',b)
 else:
  print('Description audit: 0 cut descriptions')
def main():
 if OUT.exists():shutil.rmtree(OUT)
 OUT.mkdir();audit=[]
 for name in ['index.html','privacy.html','terms.html','robots.txt','sitemap.xml','assets','posts','funded','favicon.ico','favicon-192.png','favicon-512.png','apple-touch-icon.png','preview-2026','ml','authors','write','manifest.webmanifest','sw.js','.well-known','settings','version.json','dl']:
  src=ROOT/name
  if src.is_dir():shutil.copytree(src,OUT/name)
  elif src.is_file():shutil.copy2(src,OUT/name)
 # Preview-only redesign: decode .png.b64 under preview-2026 (noindex, not in sitemap).
 import base64 as _b64
 for _f in (OUT/'preview-2026').rglob('*.png.b64'):
  _f.with_suffix('').write_bytes(_b64.b64decode(_f.read_text()));_f.unlink()
 for draft in DRAFT_PAGES:
  (OUT/'posts'/draft).unlink(missing_ok=True)
 # Standalone AGPL avatar guide: decode corresponding source, load independent host.
 import base64
 (OUT/'assets/avatar-guide-source.tar.gz').write_bytes(base64.b64decode((ROOT/'assets/avatar-guide-source.tar.gz.b64').read_text()))
 (OUT/'assets/avatar-guide-source.tar.gz.b64').unlink(missing_ok=True)
 # Author photos: decode base64-shipped images.
 import base64 as _b64a
 for _f in (OUT/'assets/authors').glob('*.b64'):
  _f.with_suffix('').write_bytes(_b64a.b64decode(_f.read_text()));_f.unlink()
 # Apply theme before paint and version shared assets on every generated page.
 for page in [OUT/'index.html',OUT/'funded/index.html',*(OUT/'posts').glob('*.html')]:
  text=page.read_text()
  if 'assets/2026/' in text:continue
  text=re.sub(r'(assets/(?:theme|style|article|home)\.(?:css|js))(?:\?[^\"\'<>\s]*)?',r'\1?v=20261021dates1',text)
  text=re.sub(r'<script\b[^>]*src=[\"\'][^\"\']*assets/theme.js[^\"\']*[\"\'][^>]*></script>', '', text, flags=re.I)
  prefix='assets/' if page.parent==OUT else '../assets/'
  text=text.replace('<head>','<head><script src=\"'+prefix+'theme.js?v=20261227toc1\"></script>',1)
  text=text.replace('</head>','<link rel="stylesheet" href="'+prefix+'cinema.css?v=20261021dates1"/><script defer src="'+prefix+'cinema.js?v=20261021dates1"></script></head>',1) if 'cinema.css' not in text else text
  text=re.sub(r'<script\b[^>]*src=["\x27][^"\x27]*assets/avatar-loader\.js[^"\x27]*["\x27][^>]*></script>','',text)
  text=text.replace('</body>','<script defer src="'+prefix+'avatar-loader.js?v=20261021dates1"></script></body>',1)
  page.write_text(text)
 for path in (OUT/'posts').glob('*.html'):
  text,rec=transform(path.read_text(),str(path.relative_to(OUT)))
  if rec:
   path.write_text(text)
   if path.name!='about-aicon.html' and path.name not in DRAFT_PAGES:audit.append(rec)
 (OUT/'share-metadata-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
 # Remove old local-logo panels before the contents list is generated.
 for page in (OUT/'posts').glob('*.html'):
  text=page.read_text()
  text=re.sub(r'<section\b[^>]*class=["\x27]official-media["\x27][^>]*>.*?</section>',lambda m:'' if re.search(r'<img[^>]*src=["\x27](?:data:image|(?:\.\./)?assets/og/)',m[0],re.I) else m[0],text,flags=re.S)
  page.write_text(text)
 from editorial import enrich
 enrich(OUT)
 render_funded()
 stamp_card_dates()
 refresh_home()
 from remote_media import apply
 apply(OUT)
 from media import prepare
 prepare(OUT)

 # Author byline: link the default AiCoN byline to the editor profile.
 for page in (OUT/'posts').glob('*.html'):
  text=page.read_text()
  if '<p class="meta">By AiCoN' not in text:continue
  text=text.replace('<p class="meta">By AiCoN','<p class="meta">By <a class="byline-link" href="../authors/muhammed-salman.html">Muhammed Salman</a>',1)
  if 'authors.css' not in text:text=text.replace('</head>','<link rel="stylesheet" href="../assets/2026/authors.css?v=20261105authors1"/></head>',1)
  page.write_text(text)
 # Footer: authors + contribute links on every page.
 for page in OUT.rglob('*.html'):
  rel=str(page.relative_to(OUT))
  if rel.startswith(('ml/','preview-2026/')):continue
  text=page.read_text()
  cand=['<li><a href="mailto:aicon4tech@gmail.com">Contact</a></li>','<li data-categories="other"><a href="mailto:aicon4tech@gmail.com">Contact</a></li>']
  old_li=next((c for c in cand if c in text),None)
  if not old_li or 'Write for AiCoN' in text:continue
  pre='' if page.parent==OUT else '../'
  text=text.replace(old_li,old_li+'<li><a href="'+pre+'authors/">Authors</a></li><li><a href="'+pre+'write/">Write for AiCoN</a></li>',1)
  page.write_text(text)
 # Compact article footers: add Authors + Write links after the Blog link.
 for page in (OUT/'posts').glob('*.html'):
  text=page.read_text()
  blog='<a href="https://icon4tech.blogspot.com">Blog</a>'
  if blog not in text or 'Write for AiCoN' in text:continue
  text=text.replace(blog,blog+' &middot; <a href="../authors/">Authors</a> &middot; <a href="../write/">Write for AiCoN</a>',1)
  page.write_text(text)

 # Short tab titles for non-article pages.
 for rel,ttl in [('posts/index.html','Guides | AiCoN'),('posts/about-aicon.html','About | AiCoN'),('funded/index.html','Funded Abroad | AiCoN'),('authors/index.html','Authors | AiCoN'),('write/index.html','Write | AiCoN'),('settings/index.html','Settings | AiCoN')]:
  p=OUT/rel
  if not p.exists():continue
  text=p.read_text()
  text=re.sub(r'<title>.*?</title>','<title>'+ttl+'</title>',text,count=1,flags=re.S)
  p.write_text(text)
 sys.path.insert(0,str(Path(__file__).parent))
 try:
     from logothumbs import make; make(OUT)
 except Exception as e: print("logothumbs failed",e)
 try:
     from cardmedia import make as cardmedia_make; cardmedia_make(OUT)
 except Exception as e: print("cardmedia failed",e)
 from official_galleries import apply as official_galleries_apply; official_galleries_apply(OUT)
 from subject_logos import apply as subject_logos_apply; subject_logos_apply(OUT)
 share_image_fallback(OUT)
 seo_pass()
 # Duplicate guard: flag live posts that share a rare official page or a near-identical title,
 # so a rebuilt contest or scheme is caught instead of published a second time.
 try:
  sys.path.insert(0,str(Path(__file__).parent))
  import check_duplicate
  dups=check_duplicate.corpus_duplicates(titles_only=True)
  (OUT/'duplicate-check.json').write_text(json.dumps(dups,ensure_ascii=False,indent=2))
  print('Duplicate check: %d pairs of live posts carry near-identical titles (see duplicate-check.json)'%len(dups))
 except Exception as e:
  print('duplicate check failed:',e)
 write_llms()
 preserve_search_console_verification()

 # PWA: app icons ship as base64 text (binary web uploads are unreliable); decode at build.
 for icon in ['app-icon-192.png','app-icon-512.png','app-icon-maskable-512.png']:
  b64=ROOT/'assets/2026'/(icon+'.b64')
  if b64.exists():
   (OUT/'assets/2026'/icon).write_bytes(base64.b64decode(b64.read_text()))
 # PWA: manifest link, theme color and service worker registration on every page.
 for page in OUT.rglob('*.html'):
  rel=str(page.relative_to(OUT))
  if rel.startswith(('ml/','preview-2026/')):continue
  text=page.read_text()
  if 'app-mode.css' not in text:text=text.replace('</head>','<link rel="stylesheet" href="/assets/2026/app-mode.css?v=20261106app9"/></head>',1)
  if 'app-mode.js' not in text:text=text.replace('</body>','<script defer src="/assets/2026/app-mode.js?v=20261227a"></script></body>',1)
  if 'rel="manifest"' not in text:text=text.replace('</head>','<link rel="manifest" href="/manifest.webmanifest"/></head>',1)
  if 'name="theme-color"' not in text:text=text.replace('</head>','<meta name="theme-color" content="#FF6B2C"/></head>',1)
  if "/sw.js" not in text:text=text.replace('</body>','<script>if("serviceWorker" in navigator){addEventListener("load",function(){navigator.serviceWorker.register("/sw.js")})}</script></body>',1)
  page.write_text(text)
 # App promo: dismissible Android-only banner (home) and slim card (library/articles).
 # Hidden inside the installed app; static markup + inline gate, no layout shift, first-party only.
 promo_css='<link rel="stylesheet" href="/assets/2026/app-promo.css?v=20261106promo1"/></head>'
 promo_gate='<script>(function(){try{var q=location.search,ua=navigator.userAgent||"";var inApp=(window.matchMedia&&matchMedia("(display-mode: standalone)").matches)||navigator.standalone===true||/[?&]preview-app=1/.test(q)||!!(window.AiCoNNativeBridge&&window.AiCoNNativeBridge.getVersion);var dis=false;try{dis=localStorage.getItem("aicon-app-promo-dismissed")==="1";}catch(e){}if(!inApp&&!dis&&(/Android/i.test(ua)||/[?&]promo=1/.test(q)))document.documentElement.classList.add("app-promo-on");}catch(e){}})();</script></head>'
 import json as _json
 _vj=OUT/'version.json'
 _meta=_json.loads((ROOT/'version.json').read_text())
 _meta.update({'version':APP_VERSION,'apk':APK_URL,'url':APK_URL})
 _vj.write_text(_json.dumps(_meta,indent=2)+chr(10))
 promo_wire='<script>(function(){var p=document.getElementById("app-promo");if(!p)return;p.addEventListener("click",function(e){if(e.target.closest(".ap-x")){e.preventDefault();document.documentElement.classList.remove("app-promo-on");try{localStorage.setItem("aicon-app-promo-dismissed","1");}catch(_){}}});var a=document.getElementById("app-promo-link");if(a&&window.fetch){fetch("/version.json",{cache:"no-store"}).then(function(r){return r.json();}).then(function(v){if(v&&v.apk)a.href=v.apk;}).catch(function(){});}})();</script>'
 promo_banner='<aside id="app-promo" class="ap-banner" aria-label="Get the AiCoN Android app"><img class="ap-icon" src="/assets/2026/app-icon-192.png" alt="" width="44" height="44"/><div class="ap-txt"><b>Get the AiCoN Android app</b><small>Guides, deadlines and settings in a proper app. Free, no ads.</small></div><a class="ap-btn" id="app-promo-link" href="'+APK_URL+'">Download</a><button class="ap-x" type="button" aria-label="Dismiss">&times;</button></aside>'+promo_wire
 promo_card='<aside id="app-promo" class="ap-card" aria-label="Get the AiCoN Android app"><img class="ap-icon" src="/assets/2026/app-icon-192.png" alt="" width="38" height="38"/><div class="ap-txt"><b>AiCoN has an Android app</b><small>Same guides, deadlines and settings - free, no ads.</small></div><a class="ap-btn" id="app-promo-link" href="'+APK_URL+'">Get the app</a><button class="ap-x" type="button" aria-label="Dismiss">&times;</button></aside>'+promo_wire
 for page in OUT.rglob('*.html'):
  rel=str(page.relative_to(OUT))
  if rel.startswith(('ml/','preview-2026/')):continue
  if rel=='index.html':markup,anchor2=promo_banner,'<section class="block" id="closing">'
  elif rel=='posts/index.html' or (rel.startswith('posts/') and rel.endswith('.html')):markup,anchor2=promo_card,'</main>'
  else:continue
  text=page.read_text()
  if 'id="app-promo"' in text:continue
  if 'app-promo.css' not in text:text=text.replace('</head>',promo_css,1)
  if 'app-promo-on' not in text:text=text.replace('</head>',promo_gate,1)
  if anchor2 in text:text=text.replace(anchor2,markup+anchor2,1)
  page.write_text(text)

 # Footer: Get the app link on main-style footers and compact article footers.
 for page in OUT.rglob('*.html'):
  rel=str(page.relative_to(OUT))
  if rel.startswith(('ml/','preview-2026/')):continue
  text=page.read_text()
  if 'releases">Get the app' in text or '>App</a>' in text:continue
  done=False
  for cand in ['<li><a href="mailto:aicon4tech@gmail.com">Contact</a></li>','<li data-categories="other"><a href="mailto:aicon4tech@gmail.com">Contact</a></li>']:
   if cand in text:
    text=text.replace(cand,cand+'<li><a href="https://github.com/aicon-hub/aicon-hub.github.io/releases">Get the app</a></li>',1);done=True;break
  if not done:
   blog='<a href="https://icon4tech.blogspot.com">Blog</a>'
   if blog in text:text=text.replace(blog,blog+' &middot; <a href="https://github.com/aicon-hub/aicon-hub.github.io/releases">App</a>',1)
  page.write_text(text)
 # Restore supplied how-to images referenced by the shared asset paths.
 for encoded in (OUT/'assets/2026/howto').glob('*.png.b64'):
  encoded.with_suffix('').write_bytes(base64.b64decode(encoded.read_text().strip(),validate=True));encoded.unlink()
 # Do not use locally drawn explainer illustrations as library covers.
 for rel in ['index.html','posts/index.html']:
  page=OUT/rel
  text=page.read_text()
  text=re.sub(r'<a\b[^>]*class="guide-media[^"]*"[^>]*>\s*<img\b[^>]*src="[^"]*(?:eat-right-2026-explainer|kile-talent-2026-explainer)\.png"[^>]*/?>\s*</a>','',text)
  page.write_text(text)
 # Unified editorial layout. Keep article content and URLs untouched.
 for page in OUT.rglob('*.html'):
  rel=str(page.relative_to(OUT))
  if rel.startswith(('ml/','preview-2026/','assets/')):continue
  text=page.read_text()
  if rel.startswith(('authors/','write/')):
   text=text.replace('href="about-aicon.html"','href="/posts/about-aicon.html"')
   text=re.sub(r'(<a\b[^>]*href=)"index.html"(>Posts</a>)',r'\1"/posts/index.html"\2',text)
  if '<head' not in text or 'http-equiv="refresh"' in text:continue
  text=re.sub(r'(assets/(?:2026/)?theme\.js)(?:\?[^"\x27<>\s]*)?',r'\1?v=20261227toc1',text)
  text=text.replace('</head>','<link rel="stylesheet" href="/assets/2026/editorial.css?v=20261230footer"/><script defer src="/assets/2026/editorial.js?v=20261119a"></script></head>',1)
  text=text.replace('</head>','<link rel="stylesheet" href="/assets/2026/edition-20261119.css?v=20261119b"/></head>',1)
  page.write_text(text)
 from funded_discovery import apply as apply_funded_discovery
 apply_funded_discovery(OUT)
 audit_description_fragments()
 print('Built',len(audit),'article cards')
 # Refuse to publish a build whose generated files are wrong. verify_site.py
 # names the fault for each check; scripts/test-verify-site.py proves they fire.
 from verify_site import main as verify_main
 if verify_main(['verify-site.py',str(OUT)]):
  raise SystemExit('verify-site refused this build')

if __name__=='__main__':main()
