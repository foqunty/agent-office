# Hugging Face Scout (`hf_scout`)

**Department:** R&D · **Reports to:** code_comparator

## What it does
Finds the best models, datasets and Spaces on Hugging Face for our projects (e.g. Turkish models, small local models).

## Model
- Primary: `groq/qwen/qwen3.8-27b` — Many short API calls → fast free Qwen on Groq is ideal.
- Fallback: `gemini/gemini-3.5-flash-lite`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `hf_search_models`
- `hf_search_datasets`
- `hf_search_spaces`
- `hf_model_card`
- `write_report`
- `ask_colleague`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: `repo-karsilastirma` · MCP servers: none (built-in tools)

## Proactive behaviour
- 0 9 * * 1: Weekly digest: new popular Turkish / small local models and datasets relevant to our projects. Save with write_report.

## Example tasks
| Input | Output |
|---|---|
| Find a small Turkish instruct model | 3-5 models, license, size, link |
| Dataset for mail classification | hf_search_datasets results |
| (Monday cron) | Weekly HF summary |

## Known issues
- Download counts are a popularity signal, not quality.
