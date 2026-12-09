"""Reproduce the CPU comparison without crawling or changing the published catalogue."""
import argparse
import json
from pathlib import Path
import resource
from subprocess import check_output
import sys
from time import perf_counter

from compare_semantic import measure
from semantic import MODEL_FILES, MODEL_URL, NEGATIVES, POSITIVES, REVIEW_MARGIN, SemanticAssessor, prepare_model

MODELS = {
    'small': (MODEL_URL, MODEL_FILES),
    'base': (
        'https://huggingface.co/intfloat/multilingual-e5-base/resolve/d128750597153bb5987e10b1c3493a34e5a4502a/',
        {
            'model.onnx': ('onnx/model_qint8_avx512_vnni.onnx', '2523551878658b305550d8759443822dbfda9ed9c8012ef2c354ba2c5b9de503', 280_000_000),
            'tokenizer.json': ('tokenizer.json', '62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626', 20_000_000),
        },
    ),
    'gte': (
        'https://huggingface.co/onnx-community/gte-multilingual-reranker-base/resolve/ee64367e35a2db0da46bb6497e13a18f8bd585cb/',
        {
            'model.onnx': ('onnx/model_int8.onnx', 'ccf51dba7f8aa9205753761cfaa68c55f741792501463a3bf25d7e5bcdac7c35', 345_000_000),
            'tokenizer.json': ('tokenizer.json', '3ffb37461c391f096759f4a9bbbc329da0f36952f88bab061fcf84940c022e98', 20_000_000),
        },
    ),
}
GTE_THRESHOLD = 0.5


class RerankedAssessment:
    """Compare the best E5 passage against the same positive and negative definitions."""
    def __init__(self, retriever, folder):
        import numpy as np
        import onnxruntime as rt
        from tokenizers import Tokenizer

        self.retriever = retriever
        self.np = np
        options = rt.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.model = rt.InferenceSession(str(folder/'model.onnx'), sess_options=options,
                                         providers=['CPUExecutionProvider'])
        self.tokenizer = Tokenizer.from_file(str(folder/'tokenizer.json'))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=1, pad_token='<pad>')

    @property
    def scored(self):
        return self.retriever.scored

    @property
    def error(self):
        return self.retriever.error

    def assess(self, title, body):
        result = self.retriever.assess(title, body)
        if result is None:
            return None
        excerpt = result['passage']
        tokens = self.tokenizer.encode_batch([(reference, excerpt) for reference in (*POSITIVES, *NEGATIVES)])
        inputs = {key: self.np.asarray([getattr(item, attr) for item in tokens], dtype=self.np.int64)
                  for key, attr in [('input_ids','ids'), ('attention_mask','attention_mask'), ('token_type_ids','type_ids')]}
        logits = self.model.run(None, inputs)[0].ravel()
        return {'passage':excerpt,
                'margin':round(float(max(logits[:len(POSITIVES)])-max(logits[len(POSITIVES):])), 4)}


def assess_model(model, folder, sample):
    start = perf_counter()
    engine = SemanticAssessor(folder/('base' if model=='base' else 'small'), maximum=len(sample['cases']))
    if model=='gte':
        engine = RerankedAssessment(engine, folder/'gte')
    setup = perf_counter()-start
    threshold = GTE_THRESHOLD if model=='gte' else REVIEW_MARGIN
    result = measure(sample['cases'], engine, threshold, model)
    if engine.error:
        raise RuntimeError(engine.error)
    result['model_setup_seconds'] = round(setup, 3)
    result['peak_rss_mib'] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024, 1)
    result['inference_controls'] = sum(not case['expected'] and case['margin'] is not None for case in result['cases'])
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('--model', choices=tuple(MODELS))
    args = parser.parse_args()
    sample = json.loads(args.dataset.read_text())
    if args.model:
        result = assess_model(args.model, args.folder, sample)
    else:
        for name, (base_url, files) in MODELS.items():
            prepare_model(args.folder/name, base_url, files)
        results = {
            model:json.loads(check_output([sys.executable, __file__, str(args.folder), str(args.dataset),
                                           '--model', model], text=True))
            for model in MODELS
        }
        result = {'sample_date':sample['date'], 'deployment':'shadow', 'models':results}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
