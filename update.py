import json, re, urllib.request, datetime as d, html, pathlib
P=pathlib.Path(__file__).parent; now=d.datetime.now(d.timezone.utc)
patterns={'Marketing junior':r'marketing assistant|marketing associate|marketing coordinator|graduate.*marketing|junior.*marketing|marketing intern|entry.level.*marketing|marketing trainee|marketing specialist|marketing graduate','Partner / Channel':r'partner marketing|channel marketing|partner operations|partner onboarding|channel operations|partner coordinator','Campañas / Digital':r'campaign (operations|coordinator|assistant|specialist)|email marketing|digital marketing|content marketing|marketing operations','CRM / Revenue Ops':r'crm|revenue operations|sales operations|gtm operations|sales enablement','Operaciones / Ventas':r'operations coordinator|business operations|inside sales|account coordinator|sales coordinator|sales administrator|sales support specialist|inbound sales|order management'}
def fetch(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'CareerRadar/1.0','Accept':'application/json'}),timeout=35) as r:return json.load(r)
def assess(title, desc, cat):
 text=re.sub(r'\s+', ' ', desc.lower()).replace('–','-').replace('—','-')
 marketing=bool(re.search(r'marketing|campaign|content|digital',title,re.I))
 cold=r'cold[ -]call(?:ing|s)?|outbound (?:phone )?calls|telephone prospecting|phone prospecting|llamadas en fr[ií]o|telemarketing'
 for m in re.finditer(cold,text):
  before=text[max(0,m.start()-45):m.start()]
  if not re.search(r'(?:no|without|zero|not required to do)\s+(?:any\s+)?$',before):return None
 if re.search(r'commission[ -]only',text):return None
 if not marketing:
  if re.search(r'no (?:cold[ -]call(?:ing|s)?|outbound calls)|without cold[ -]calling|zero cold[ -]calling',text):return ('Alta compatibilidad','La descripción indica ausencia de llamadas en frío; verificar demás requisitos.')
  return ('Requiere revisión','No se confirma ausencia de prospección telefónica en frío.')
 years=r'(?:at least |minimum(?: of)? |mínimo(?: de)? )?(\d+|one|two|three|four|five|six|un|dos|tres|cuatro|cinco)(?:\s*(?:-|to|a)\s*\d+)?\s*\+?\s*(?:years?|años?)'
 for m in re.finditer(years,text):
  context=text[max(0,m.start()-75):min(len(text),m.end()+100)]
  if not re.search(r'experience|experiencia|background',context):continue
  if re.search(r'marketing|paid media|seo|campaign|advertising|publicidad',context):
   if re.search(r'preferred|nice to have|a plus|desirable|deseable|not required|or (?:sales|business|related|equivalent)',context):return ('Requiere revisión','Experiencia mencionada; comprobar si es opcional o transferible.')
   return None
  return ('Requiere revisión','Experiencia previa mencionada; verificar área y equivalencias.')
 if re.search(r'no (?:prior |previous |marketing )?experience (?:required|necessary|needed)|career changers?|sin experiencia|no se requiere experiencia|(?:sales|business) experience (?:accepted|welcome)',text):return ('Alta compatibilidad','Indica apertura a principiantes o experiencia transferible.')
 return ('Requiere revisión','No se confirma que acepte candidatos sin experiencia específica en marketing.')
def normalize(j,source):
 title=j.get('title') or ''; desc=html.unescape(re.sub('<[^>]+>',' ',j.get('description') or '')); loc=j.get('candidate_required_location') or ', '.join(str(x.get('name','') if isinstance(x,dict) else x) for x in j.get('locationRestrictions',[]) or []); loc=loc or 'Sin región indicada'
 if not re.search(r'colombia|latam|latin america|south america|worldwide|anywhere|global|americas',loc,re.I):return
 if re.search(r'\b(senior|sr\.?|director|head|principal|vp|customer service|customer support|customer success|sales development representative|business development representative)\b',title,re.I):return
 if re.search(r'\bmanager\b',title,re.I) and not re.search(r'graduate|junior|associate',title,re.I):return
 cat=next((k for k,v in patterns.items() if re.search(v,title,re.I)),None)
 if not cat:return
 assessment=assess(title,desc,cat)
 if not assessment:return
 date=j.get('publication_date') or j.get('pubDate')
 try:dt=d.datetime.fromtimestamp(date/1000 if date>1e12 else date,d.timezone.utc) if isinstance(date,(float,int)) else d.datetime.fromisoformat(str(date).replace('Z','+00:00'));dt=dt.replace(tzinfo=dt.tzinfo or d.timezone.utc)
 except:return
 if not 0<=(now-dt).total_seconds()<=30*86400:return
 url=j.get('applicationLink') or j.get('url');
 if not isinstance(url,str) or not url.startswith('https://'):return
 salary=j.get('salary') or 'No publicado'; lo=j.get('minSalary'); hi=j.get('maxSalary'); currency=j.get('currency'); period=j.get('salaryPeriod')
 if lo or hi:salary=f'{currency or "Moneda no indicada"} {lo or "?"}–{hi or "?"} / {period or "periodo no indicado"}'
 skills=[s for s in ['Salesforce','Apollo','GoHighLevel','CRM','B2B','onboarding','campaign','automation','partner','email','coordination'] if re.search(r'\b'+s+r'\b',desc,re.I)]
 return dict(match=assessment[0],reason=assessment[1],title=title,company=j.get('company_name') or j.get('companyName') or '',loc=loc,date=dt.isoformat(),url=url,salary=str(salary),source=source,cat=cat,skills=skills,contract=j.get('job_type') or j.get('employmentType') or 'No indicado')
def main():
 jobs=[]; stats={};errors={}
 for source in ['Himalayas','Remotive']:
  try:
   raw=[]
   for offset in (range(0,1000,20) if source=='Himalayas' else [0]):
    batch=fetch(f'https://himalayas.app/jobs/api?limit=20&offset={offset}' if source=='Himalayas' else 'https://remotive.com/api/remote-jobs').get('jobs',[]);raw.extend(batch)
    if len(batch)<20:break
   stats[source]=len(raw)
   for j in raw:
    x=normalize(j,source)
    if x:jobs.append(x)
  except Exception as e:errors[source]=str(e)
 if not stats:raise RuntimeError(str(errors))
 unique={}
 for j in sorted(jobs,key=lambda x:x['date'],reverse=True):unique.setdefault((j['company'].lower(),j['title'].lower()),j)
 (P/'jobs.json').write_text(json.dumps(dict(updated=now.isoformat(),jobs=list(unique.values()),stats=stats,errors=errors),ensure_ascii=False))
if __name__=='__main__':main()
