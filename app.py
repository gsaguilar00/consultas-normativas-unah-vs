import os, re, sqlite3, io
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE=Path(__file__).resolve().parent
DB=BASE/'normativa.db'
app=FastAPI(title='Plataforma Interactiva de Consultas Normativas')
app.mount('/static',StaticFiles(directory=BASE/'static'),name='static')

def connect():
    con=sqlite3.connect(DB)
    con.row_factory=sqlite3.Row
    return con

def init():
    with connect() as con:
        con.execute('CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY, name TEXT, content TEXT, uploaded TEXT DEFAULT CURRENT_TIMESTAMP)')
        con.execute('CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(doc_id UNINDEXED, page UNINDEXED, text)')
init()

@app.get('/')
def home(): return FileResponse(BASE/'static'/'index.html')

@app.get('/api/docs')
def docs():
    with connect() as con:
        return [dict(r) for r in con.execute('SELECT id,name,uploaded FROM docs ORDER BY id DESC')]

@app.post('/api/docs')
async def upload(file:UploadFile=File(...)):
    name=Path(file.filename or 'documento').name
    ext=Path(name).suffix.lower()
    if ext not in ('.pdf','.docx','.txt'): raise HTTPException(400,'Formato admitido: PDF, DOCX o TXT.')
    raw=await file.read()
    if len(raw)>15*1024*1024: raise HTTPException(413,'Máximo 15 MB por archivo.')
    try:
        if ext=='.pdf':
            import fitz
            pdf=fitz.open(stream=raw,filetype='pdf')
            pages=[(i+1,p.get_text()) for i,p in enumerate(pdf)]
        elif ext=='.docx':
            from docx import Document
            text='\n'.join(p.text for p in Document(io.BytesIO(raw)).paragraphs)
            pages=[(1,text)]
        else: pages=[(1,raw.decode('utf-8-sig'))]
    except Exception: raise HTTPException(400,'No se pudo leer el documento.')
    pages=[(p,t.strip()) for p,t in pages if t.strip()]
    if not pages: raise HTTPException(400,'No se encontró texto. Los PDF escaneados requieren OCR.')
    with connect() as con:
        cur=con.execute('INSERT INTO docs(name,content) VALUES(?,?)',(name,'\n'.join(t for _,t in pages)))
        doc_id=cur.lastrowid
        for page,text in pages:
            for start in range(0,len(text),1000):
                chunk=text[start:start+1200]
                if chunk.strip(): con.execute('INSERT INTO chunks(doc_id,page,text) VALUES(?,?,?)',(doc_id,page,chunk))
    return {'id':doc_id,'name':name,'pages':len(pages)}

class Question(BaseModel):
    question:str

@app.post('/api/ask')
def ask(q:Question):
    question=q.question.strip()
    if not question or len(question)>2000: raise HTTPException(400,'Pregunta inválida (máximo 2000 caracteres).')
    terms=list(dict.fromkeys(re.findall(r'\w{4,}',question.lower(),re.UNICODE)))[:12]
    if not terms: raise HTTPException(400,'Incluye términos más específicos.')
    expression=' OR '.join('"'+x.replace('"','')+'"' for x in terms)
    with connect() as con:
        hits=[dict(r) for r in con.execute('SELECT d.name,c.page,c.text,bm25(chunks) AS score FROM chunks c JOIN docs d ON d.id=CAST(c.doc_id AS INTEGER) WHERE chunks MATCH ? ORDER BY score LIMIT 6',(expression,))]
    if not hits: return {'answer':'No encontré fragmentos relacionados en los documentos cargados. No es posible emitir una conclusión normativa fundamentada.','sources':[],'mode':'sin fundamento'}
    sources=[{'document':h['name'],'page':h['page'],'excerpt':h['text'][:650]} for h in hits]
    api_key=os.getenv('OPENAI_API_KEY','')
    if api_key:
        try:
            from openai import OpenAI
            client=OpenAI(api_key=api_key)
            context='\n\n'.join(f"Fuente {i+1}: {s['document']}, página {s['page']}\n{s['excerpt']}" for i,s in enumerate(sources))
            response=client.chat.completions.create(model=os.getenv('OPENAI_MODEL','gpt-4o-mini'),temperature=0,messages=[{'role':'system','content':'Eres un asistente de consulta normativa universitaria, no una autoridad oficial. Responde únicamente con el contexto recuperado. Distingue texto explícito de interpretación, indica incertidumbre, nunca inventes artículos ni derechos. Cita fuentes con nombre y página. Si falta información, dilo. Responde en español.'},{'role':'user','content':f'Pregunta: {question}\n\nDocumentos:\n{context}'}])
            return {'answer':response.choices[0].message.content,'sources':sources,'mode':'IA con fuentes'}
        except Exception:
            pass
    return {'answer':'Se encontraron fragmentos potencialmente relacionados. La generación de análisis con IA no está configurada o no está disponible. Revisa las fuentes mostradas; no constituyen por sí mismas una conclusión normativa.','sources':sources,'mode':'búsqueda documental'}
