"""Local E5 passage retrieval for experimental review of professional notices."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import re
from threading import Lock
from time import perf_counter

MODEL_REVISION = '614241f622f53c4eeff9890bdc4f31cfecc418b3'
MODEL_URL = f'https://huggingface.co/intfloat/multilingual-e5-small/resolve/{MODEL_REVISION}/'
MODEL_FILES = {
    'model.onnx': ('onnx/model_qint8_avx512_vnni.onnx','dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88',125_000_000),
    'tokenizer.json': ('tokenizer.json','0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39',20_000_000),
}
POSITIVES = (
    'Avviso di selezione pubblica per assumere psicologi e psicoterapeuti oppure per incarichi professionali di psicologia.',
    'Reclutamento di specialisti o esperti esterni con laurea in Psicologia, classe LM-51, per orientamento, ascolto e benessere.',
    'Concorso per uno sportello di ascolto psicologico, supporto psicopedagogico, mentoring o educazione emotiva e relazionale.',
)
NEGATIVES = (
    'Pubblicazione della graduatoria, nomina della commissione, verbale, convocazione o esito di una selezione già chiusa.',
    'Avviso per alunni o famiglie, iscrizione degli studenti a un progetto scolastico, acquisto libri o fornitura di materiali.',
    'Selezione riservata al personale interno oppure concorso per profili amministrativi, tecnici, sanitari senza requisiti di psicologia.',
)
REQUIREMENTS = re.compile(r'\b(?:requisiti (?:di accesso|specifici|di partecipazione)|titoli di studio|profil[oi] professional\w*|possono partecipare|requisiti)\b',re.I)
PROFESSION = re.compile(r'\b(?:psicolog\w*|psicoterap\w*|lm\s*[-– ]?\s*51|58\s*/\s*s|counsell?ing|mentoring|sportell[oi].{0,30}ascolto|supervisione aba)\b',re.I)
ACTIVITIES = re.compile(r'\b(?:ascolto|colloqui\w*|benessere emotivo|sostegno relazionale|regolazione emotiva|supporto psicoeducativo|educazione emotiva|parent training|supervision\w*|orientamento)\b',re.I)
E5_LIMIT = 48
REVIEW_MARGIN = 0.035


def passages(body):
    """Keep compact verbatim passages around professional and qualification signals."""
    text=' '.join(body.split())
    candidates=[]
    for pattern in (REQUIREMENTS,PROFESSION,ACTIVITIES):
        for match in pattern.finditer(text):
            left=max(0,match.start()-35)
            right=min(len(text),match.end()+155)
            if left and not text[left-1].isspace():
                left=text.find(' ',left,right)+1 or left
            if right<len(text) and not text[right].isspace():
                right=text.rfind(' ',left,right)
            excerpt=text[left:right].strip()
            if not (PROFESSION.search(excerpt) or len({m[0].lower() for m in ACTIVITIES.finditer(excerpt)})>=2):
                continue
            if len(excerpt)>=30 and all(not (left<end and right>start) for start,end,_ in candidates):
                candidates.append((left,right,excerpt))
            if len(candidates)==3:
                return [item[2] for item in candidates]
    return [item[2] for item in candidates]


def prepare_model(folder, base_url=MODEL_URL, files=MODEL_FILES):
    import requests

    folder.mkdir(parents=True,exist_ok=True)
    for name,(remote,expected,maximum) in files.items():
        dest=folder/name
        if dest.exists():
            if dest.stat().st_size<=maximum:
                with dest.open('rb') as current:
                    if hashlib.file_digest(current,'sha256').hexdigest()==expected:
                        continue
        temporary=dest.with_suffix(dest.suffix+'.tmp')
        digest=hashlib.sha256()
        size=0
        try:
            with requests.get(base_url+remote,timeout=(8,40),stream=True) as response:
                response.raise_for_status()
                with temporary.open('wb') as output:
                    for part in response.iter_content(64*1024):
                        size+=len(part)
                        if size>maximum:
                            raise ValueError(f'{name} oltre il limite dichiarato')
                        digest.update(part)
                        output.write(part)
            if digest.hexdigest()!=expected:
                raise ValueError(f'Checksum incongruente per {name}')
            temporary.replace(dest)
        finally:
            temporary.unlink(missing_ok=True)


class SemanticAssessor:
    def __init__(self,folder,maximum=E5_LIMIT):
        import numpy as np
        import onnxruntime as rt
        from tokenizers import Tokenizer

        self.np=np
        options=rt.SessionOptions()
        options.intra_op_num_threads=2
        options.inter_op_num_threads=1
        self.model=rt.InferenceSession(str(folder/'model.onnx'),sess_options=options,providers=['CPUExecutionProvider'])
        self.input_names={entry.name for entry in self.model.get_inputs()}
        self.tokenizer=Tokenizer.from_file(str(folder/'tokenizer.json'))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=1,pad_token='<pad>')
        self.references=self.embed([f'query: {reference}' for reference in (*POSITIVES,*NEGATIVES)])
        self.maximum=maximum
        self.scored=0
        self.positive=0
        self.needs_review=0
        self.error=None
        self.lock=Lock()

    def embed(self,texts):
        np=self.np
        tokens=self.tokenizer.encode_batch(texts)
        mask=np.asarray([sample.attention_mask for sample in tokens],dtype=np.int64)
        encoded=np.asarray([sample.ids for sample in tokens],dtype=np.int64)
        inputs={'input_ids':encoded,'attention_mask':mask}
        if 'token_type_ids' in self.input_names:
            inputs['token_type_ids']=np.zeros_like(encoded)
        values=self.model.run(None,inputs)[0]
        averaged=(values*mask[:,:,None]).sum(axis=1)/np.maximum(mask.sum(axis=1)[:,None],1)
        return averaged/np.maximum(np.linalg.norm(averaged,axis=1,keepdims=True),1e-12)

    def assess(self,title,body,matched=False):
        sections=passages(body)
        if not sections:
            return None
        with self.lock:
            if self.error or self.scored>=self.maximum:
                return None
            try:
                vectors=self.embed([f'passage: {title[:180]} {excerpt}' for excerpt in sections])
                affinities=vectors@self.references.T
                margins=affinities[:,:len(POSITIVES)].max(axis=1)-affinities[:,len(POSITIVES):].max(axis=1)
                best=int(margins.argmax())
                margin=round(float(margins[best]),4)
            except Exception as exc:
                self.error=str(exc)[:180]
                return None
            self.scored+=1
            if margin>=REVIEW_MARGIN:
                self.positive+=1
                if not matched:
                    self.needs_review+=1
            return {'margin':margin,'passage':sections[best]}

    def evaluate(self,title,body,matched):
        result=self.assess(title,body,matched)
        return result['margin'] if result else None


def main():
    parser=ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--benchmark',type=Path)
    args=parser.parse_args()
    prepare_model(args.folder)
    if args.benchmark:
        import resource

        start=perf_counter()
        cases=json.loads(args.benchmark.read_text())
        engine=SemanticAssessor(args.folder,maximum=len(cases))
        setup=perf_counter()-start
        rows=[]
        for case in cases:
            margin=engine.evaluate(case['title'],case['body'],case['expected'])
            rows.append({'id':case['id'],'expected':case['expected'],'margin':margin})
        print(json.dumps({'model_setup_s':round(setup,3),'inference_s':round(perf_counter()-start-setup,3),
                          'peak_rss_mib':round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1),
                          'samples':rows},ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
