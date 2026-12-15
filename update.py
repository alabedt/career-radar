import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
import json,re,urllib.request,datetime as d,html,pathlib,concurrent.futures
P=pathlib.Path(__file__).parent; now=d.datetime.now(d.timezone.utc)
def fetch(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'CareerRadar/3.0','Accept':'application/json'}),timeout=25) as r:return json.load(r)
def clean(s):return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',str(s or '')))).strip()
patterns={'Marketing / Creatividad':r'marketing|brand (assistant|coordinator)|content (assistant|coordinator|specialist|writer)|creative (assistant|coordinator)|campaign|copywriter|social media|digital project|communications (associate|coordinator|assistant)|ecommerce|e-commerce|creative producer|brand specialist','CRM / Revenue Ops':r'crm|revenue operations|sales operations|gtm operations|sales enablement|revenue enablement|marketing operations|sales ops|revops','Partner / Channel':r'partner|channel sales|dealer relations|account manage|account coordinator|account specialist|alliances|partner success|client relations','Comercial':r'inside sales|sales (coordinator|administrator|support|specialist|representative|associate)|inbound sales|order management|account executive','Operaciones':r'operations (coordinator|assistant|associate|specialist|analyst)|business operations|business coordinator|project (coordinator|assistant)|administrative coordinator|business support|business associate|executive assistant|administrative assistant|commercial operations|operations executive|operations support|business process|project management associate|virtual assistant'}
def normalize(j,source):
 title=clean(j.get('title')); desc=clean(j.get('description')); t=title.lower(); s=desc.lower(); cat=next((k for k,v in patterns.items() if re.search(v,t)),None)
 if not cat:return None,'cargo'
 if re.search(r'\b(customer (service|support)|call center|telemarket|sales development|business development representative|sdr|bdr|director|head of|vice president|chief|founder|senior|sr\.?|principal)\b',t):return None,'función excluida'
 marketing=cat=='Marketing / Creatividad' or 'marketing' in t
 if marketing and re.search(r'\b(senior|sr\.?|lead|manager|principal)\b',t):return None,'marketing senior'
 cold=r'cold[ -]call(?:ing|s)?|outbound (?:phone )?calls|phone prospecting|telephone prospecting|telemarketing|llamadas en fr[ií]o'
 for m in re.finditer(cold,s):
  if not re.search(r'(?:no|without|zero|not required to do)\s+(?:any\s+)?$',s[max(0,m.start()-45):m.start()]):return None,'llamadas en frío'
 if re.search(r'commission[ -]only',s):return None,'solo comisión'
 loc=j.get('candidate_required_location') or j.get('location') or ', '.join(str(x.get('name','') if isinstance(x,dict) else x) for x in j.get('locationRestrictions',[]) or []) or ''
 loc=clean(loc); eligible=bool(re.search(r'colombia|latam|latin america|south america|worldwide|anywhere|global|americas|\bremote\b',loc,re.I)); explicit=bool(re.search(r'colombia|latam|latin america|south america|worldwide|anywhere|global',loc,re.I))
 if loc and not eligible:return None,'ubicación'
 if re.search(r'\b(?:remote|worldwide)\b',loc,re.I) and re.search(r'\b(?:usa|united states|canada|uk|europe|emea)\b',loc,re.I) and not re.search(r'colombia|latam|latin america|south america',loc,re.I):return None,'ubicación'
 if re.search(r'\b(?:us|u\.s\.|united states|canada|uk)\s+(?:only|based candidates only)\b|must (?:reside|be located) in (?:the )?(?:us|united states|canada|uk)',s):return None,'ubicación'
 reasons=[]; score=65
 if not explicit:reasons.append('Confirmar elegibilidad desde Colombia');score-=15
 if marketing:
  for m in re.finditer(r'\b(\d+|one|two|three|four|five|six)\s*(?:[-–]\s*\d+)?\s*\+?\s*years?\s+(?:of\s+)?(?:professional\s+)?(?:experience\s+in\s+)?(?:digital\s+)?(?:marketing|advertising|seo|paid media|content marketing)',s):
   n=int(m[1]) if m[1].isdigit() else ['one','two','three','four','five','six'].index(m[1])+1
   ctx=s[max(0,m.start()-45):m.end()+65]; optional=bool(re.search(r'preferred|desirable|nice to have|a plus|or equivalent|or related|not required',ctx))
   if n>=5 and not optional:return None,'experiencia específica marketing'
   reasons.append('Verificar experiencia específica o equivalencias');score-=15
  if re.search(r'junior|assistant|entry.level|trainee|associate',t) or re.search(r'no (?:prior |previous )?experience required|career changers?',s):score+=20
  else:reasons.append('Confirmar nivel y experiencia requerida')
 else:
  if not re.search(r'no cold[ -]call|without cold[ -]call|zero cold[ -]call',s):reasons.append('Confirmar que no exige llamadas en frío');score-=5
 skills=[x for x in ['Salesforce','Apollo','GoHighLevel','CRM','B2B','onboarding','campaign','automation','partner','email','coordination'] if re.search(r'\b'+x+r'\b',desc,re.I)];score+=min(15,len(skills)*3)
 date=j.get('publication_date') or j.get('pubDate') or j.get('date')
 try:dt=d.datetime.fromtimestamp(date/1000 if date>1e12 else date,d.timezone.utc) if isinstance(date,(int,float)) else d.datetime.fromisoformat(str(date).replace('Z','+00:00'));dt=dt.replace(tzinfo=dt.tzinfo or d.timezone.utc)
 except:return None,'fecha no verificable'
 if not 0<=(now-dt).total_seconds()<=30*86400:return None,'antigüedad'
 url=j.get('applicationLink') or j.get('url')
 if not isinstance(url,str) or not url.startswith('https://'):return None,'enlace'
 salary=j.get('salary') or 'No publicado';lo=j.get('minSalary');hi=j.get('maxSalary')
 if lo or hi:salary=f'{j.get("currency") or "?"} {lo or "?"}–{hi or "?"} / {j.get("salaryPeriod") or "periodo no indicado"}'
 if str(j.get('currency','')).upper()=='USD' and hi and str(j.get('salaryPeriod','')).lower() in ('monthly','annual','yearly'):
  try:
   monthly=float(hi)/(12 if str(j.get('salaryPeriod')).lower() in ('annual','yearly') else 1)
   if monthly < (1800 if marketing else 2000):reasons.append('Salario publicado inferior al objetivo');score-=20
  except (ValueError,TypeError):pass
 return dict(title=title,company=clean(j.get('company_name') or j.get('companyName') or j.get('company')),loc=loc or 'Sin región indicada',date=dt.isoformat(),url=url,salary=str(salary),source=source,cat=cat,skills=skills,contract=clean(j.get('job_type') or j.get('employmentType') or 'No indicado'),score=min(95,score),match='Alta compatibilidad' if score>=75 and not reasons else 'Requiere revisión',reason='; '.join(reasons) or 'Cargo y habilidades alineados; verificar requisitos y salario.'),None
def source_jobs(source):
 if source=='We Work Remotely':
  raw=[]; failures=[]
  for category in ['remote-sales-and-marketing-jobs','remote-management-and-finance-jobs','remote-all-other-jobs']:
   try:
    url='https://weworkremotely.com/categories/'+category+'.rss'
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'CareerRadar/4.0'}),timeout=25) as r: root=ET.fromstring(r.read())
    for item in root.findall('./channel/item'):
     title=item.findtext('title',''); company,sep,role=title.partition(': ')
     raw.append(dict(title=role if sep else title,company=company if sep else '',location=item.findtext('region',''),description=item.findtext('description',''),date=parsedate_to_datetime(item.findtext('pubDate')).isoformat(),url=item.findtext('link')))
   except Exception as e: failures.append(str(e))
  if failures: raise RuntimeError('; '.join(failures))
  return raw
 if source=='Arbeitnow':
  return [dict(title=j.get('title'),company=j.get('company_name'),location=j.get('location'),date=j.get('created_at'),description=j.get('description'),url=j.get('url')) for j in fetch('https://www.arbeitnow.com/api/job-board-api').get('data',[]) if j.get('remote') is True]
 if source=='Himalayas':
  raw=[]
  for offset in range(0,2000,20):
   batch=fetch(f'https://himalayas.app/jobs/api?limit=20&offset={offset}').get('jobs',[]);raw.extend(batch)
   if len(batch)<20:break
  return raw
 if source=='Remotive':return fetch('https://remotive.com/api/remote-jobs').get('jobs',[])
 if source=='Remote OK':return [dict(title=j.get('position'),company=j.get('company'),location=j.get('location'),date=j.get('date'),description=j.get('description'),url=j.get('url')) for j in fetch('https://remoteok.com/api') if j.get('position')]
 if source=='Jobicy':return [dict(title=j.get('jobTitle'),company=j.get('companyName'),location=j.get('jobGeo'),date=j.get('pubDate'),description=j.get('jobDescription'),url=j.get('url'),job_type=j.get('jobType')) for j in fetch('https://jobicy.com/api/v2/remote-jobs?count=100').get('jobs',[])]
def main():
 from collections import Counter
 jobs=[];stats={};errors={};reject=Counter(); accepted={}; sources=['Himalayas','Remotive','Remote OK','Jobicy','We Work Remotely','Arbeitnow']
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  for source,f in zip(sources,[pool.submit(source_jobs,s) for s in sources]):
   try:
    raw=f.result();stats[source]=len(raw);accepted[source]=0
    for j in raw:
     try:
      x,r=normalize(j,source)
      if x:jobs.append(x);accepted[source]+=1
      else:reject[r]+=1
     except Exception:reject['registro inválido']+=1
   except Exception as e:errors[source]=str(e)
 if not stats:raise RuntimeError(str(errors))
 try:old=json.loads((P/'jobs.json').read_text()).get('jobs',[])
 except Exception:old=[]
 # Preserve recent previously classified results only for temporarily failed sources.
 for j in old:
  if j.get('source') in errors and 'score' in j and (now-d.datetime.fromisoformat(j['date'])).days<30:jobs.append(j)
 unique={}
 for j in sorted(jobs,key=lambda x:(x['score'],x['date']),reverse=True):unique.setdefault((re.sub(r'\W','',j['company'].lower()),re.sub(r'\W','',j['title'].lower())),j)
 (P/'jobs.json').write_text(json.dumps(dict(updated=now.isoformat(),jobs=list(unique.values()),stats=stats,accepted=accepted,errors=errors,rejected=dict(reject)),ensure_ascii=False))
if __name__=='__main__':main()
