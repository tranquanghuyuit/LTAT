# Running FaultLine in this `icse-26` folder

This folder keeps the original FaultLine workflow:

```text
vulnerability advisory -> flow reasoning -> branch reasoning -> test generation -> Docker validation/repair
```

No model fine-tuning is required. The real workflow uses an API-backed LLM
agent such as Claude or GPT.

## 1. Offline demo without an API key

The bundled `demo-java` case is a tiny CWE-22 Path Traversal project. It uses
`demo-replay`, a deterministic offline model, so you can demo the workflow
before entering a real API key.

```powershell
cd "D:\UIT\Lap_Trinh_An_Toan\Đồ Án\icse-26"
python -m pip install -r requirements.txt
python main.py --dataset demo-java --project demo-path-traversal --model demo-replay --verbose
```

Expected result:

- flow reasoning produces source -> intermediate -> sink;
- branch reasoning produces path conditions;
- test generation writes `PathTraversalPoVTest`;
- Docker runs the generated test;
- vulnerable version fails by reading `FAULTLINE_SECRET`;
- fixed version passes.

## 2. Real LLM run after adding an API key

Example with Claude:

```powershell
$env:ANTHROPIC_API_KEY="your_key_here"
python main.py --dataset demo-java --project demo-path-traversal --model claude37 --verbose
```

Example with OpenAI:

```powershell
$env:OPENAI_API_KEY="your_key_here"
python main.py --dataset demo-java --project demo-path-traversal --model gpt4o --verbose
```

Example with an OpenAI-compatible gateway:

```powershell
$env:OPENAI_API_KEY="your_key_here"
$env:OPENAI_BASE_URL="https://api.freemodel.dev/v1"
$env:OPENAI_MODEL="gpt-4o"
python main.py --dataset demo-java --project demo-path-traversal --model freemodel-openai --verbose
```

Example with an Anthropic-compatible gateway:

```powershell
$env:ANTHROPIC_API_KEY="your_key_here"
$env:ANTHROPIC_BASE_URL="https://cc.freemodel.dev"
$env:ANTHROPIC_MODEL="claude-3-7-sonnet-20250219"
python main.py --dataset demo-java --project demo-path-traversal --model freemodel-claude --verbose
```

## 3. Official CWE-Bench-Java cases

The repository includes advisories and generated result patches, but cloned
copies usually do not include:

- `data/cwe-bench-java/project-sources/`
- `data/cwe-bench-java/java-env/`

Those must be prepared before running official cases. Once the project source
and Java environment are present, run:

```powershell
python main.py --dataset cwe-bench-java --project zeroturnaround__zt-zip_CVE-2018-1002201_1.12 --model claude37 --verbose
```

For presentation, you can also inspect the official generated patches in:

```text
results/faultline_java/
results/faultline_primevul/
```
