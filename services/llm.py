import requests
import json
import re
from config import USE_LOCAL, LOCAL_MODEL, GROQ_API_KEY

OLLAMA_URL = "http://localhost:11434/api/generate"
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

# Default model for Groq - fast and cost-effective
GROQ_MODEL = "llama3-8b-8192"  # Options: llama3-8b-8192, llama3-70b-8192, mixtral-8x7b-32768, gemma-7b-it

def ask_llm(context, question):
    """
    Standard LLM query for general legal questions.
    Supports both local Ollama and Groq API.
    """
    prompt = f"""
You are a legal assistant.

ONLY answer using the legal context provided.

If the answer is not in the context, say:
"Not found in provided legal sources."

LEGAL CONTEXT:
{context}

QUESTION:
{question}

Give:
• legal explanation
• sections involved
• short summary

"""
    
    # Use Groq API if available and USE_LOCAL is False
    if not USE_LOCAL and GROQ_API_KEY:
        return _ask_groq_text(prompt)
    
    # Fall back to local Ollama
    if USE_LOCAL:
        return _ask_ollama_text(prompt)
    
    return "LLM disabled. Set USE_LOCAL=true for Ollama or set GROQ_API_KEY for cloud API."

def _ask_ollama_text(prompt: str) -> str:
    """Query local Ollama instance."""
    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": LOCAL_MODEL,
                "prompt": prompt,
                "stream": False
            },
            timeout=120
        )
        return response.json().get("response", "⚠️ LLM returned empty response.")
    except Exception as e:
        return f"⚠️ LLM Error: {str(e)}"

def _ask_groq_text(prompt: str) -> str:
    """Query Groq API for text response."""
    try:
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": GROQ_MODEL,
            "messages": [
                {"role": "system", "content": "You are a legal assistant specializing in Indian law."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.3,
            "max_tokens": 4000
        }
        
        response = requests.post(GROQ_API_URL, headers=headers, json=data, timeout=60)
        response.raise_for_status()
        
        result = response.json()
        return result["choices"][0]["message"]["content"]
        
    except requests.exceptions.HTTPError as e:
        if response.status_code == 401:
            return "⚠️ Groq API Error: Invalid API key. Check your GROQ_API_KEY."
        elif response.status_code == 429:
            return "⚠️ Groq API Error: Rate limit exceeded. Please wait a moment."
        return f"⚠️ Groq API Error: {str(e)}"
    except Exception as e:
        return f"⚠️ Groq API Error: {str(e)}"

def ask_llm_json(prompt: str, max_retries: int = 3) -> dict:
    """
    Query LLM and return structured JSON response.
    Used by agents for structured legal argument generation.
    Supports both local Ollama and Groq API.
    
    Args:
        prompt: The prompt with JSON format instructions
        max_retries: Number of retries if JSON parsing fails
    
    Returns:
        Parsed JSON dictionary or error dict
    """
    
    # Use Groq API if available and USE_LOCAL is False
    if not USE_LOCAL and GROQ_API_KEY:
        return _ask_groq_json(prompt, max_retries)
    
    # Fall back to local Ollama
    if not USE_LOCAL:
        return {"error": "LLM disabled. Set USE_LOCAL=true or set GROQ_API_KEY.", "response": None}
    
    # Add explicit JSON instruction - phi3 specific formatting
    json_prompt = prompt + """

CRITICAL INSTRUCTIONS:
1. Respond ONLY with a valid JSON object
2. Do NOT use markdown code blocks (no ```json)
3. Do NOT add any text before or after the JSON
4. Ensure all strings are properly quoted with double quotes
5. Ensure no trailing commas in arrays or objects
6. The response must start with { and end with }

Your entire response must be parseable by json.loads()
"""

    for attempt in range(max_retries):
        try:
            # Build request - NO format parameter for phi3 compatibility
            request_data = {
                "model": LOCAL_MODEL,
                "prompt": json_prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,  # Lower temperature for more consistent JSON
                    "num_predict": 4000  # Ensure enough tokens for full response
                }
            }
            
            response = requests.post(
                OLLAMA_URL,
                json=request_data,
                timeout=180
            )
            
            response_data = response.json()
            text_response = response_data.get("response", "")
            
            # DEBUG: Print what we got
            print(f"🔍 LLM Response (attempt {attempt + 1}): length={len(text_response)}")
            if len(text_response) < 200:
                print(f"   Raw: {repr(text_response)}")
            else:
                print(f"   Preview: {text_response[:200]}...")
            
            text_response = text_response.strip()
            
            # Handle empty response
            if not text_response:
                print(f"⚠️ Empty response from LLM")
                if attempt < max_retries - 1:
                    continue
                else:
                    return {
                        "error": "LLM returned empty response",
                        "_fallback": True,
                        "partial_parse": {}
                    }
            
            # Clean up common phi3 issues
            # Remove markdown code blocks if present
            json_match = re.search(r'```(?:json)?\s*(.*?)\s*```', text_response, re.DOTALL)
            if json_match:
                text_response = json_match.group(1).strip()
                print(f"   Extracted from markdown code block")
            
            # Find the outermost JSON object
            # Look for the first { and last } to handle extra text
            start_idx = text_response.find('{')
            end_idx = text_response.rfind('}')
            
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                text_response = text_response[start_idx:end_idx+1]
            
            # Clean up common JSON issues
            # Remove trailing commas before closing brackets
            text_response = re.sub(r',(\s*[}\]])', r'\1', text_response)
            
            # Fix common phi3 JSON errors
            # Fix missing commas between properties
            text_response = re.sub(r'"\s*}\s*"', '"}, "', text_response)
            text_response = re.sub(r'"\s*]\s*"', '"], "', text_response)
            
            # Fix unescaped newlines in strings
            text_response = re.sub(r'(?<!\\)\n', ' ', text_response)
            
            # Fix single quotes to double quotes (common phi3 error)
            text_response = re.sub(r"'([^']*)':", r'"\1":', text_response)
            text_response = re.sub(r":\s*'([^']*)'", r': "\1"', text_response)
            
            # Parse JSON with aggressive repair
            try:
                parsed = json.loads(text_response)
            except json.JSONDecodeError as e:
                print(f"   JSON parse failed: {str(e)[:100]}")
                print(f"   Text preview: {text_response[:300]}...")
                
                # Try aggressive repair using the dedicated repair function
                try:
                    repaired = _repair_json(text_response)
                    parsed = json.loads(repaired)
                    print(f"   ✅ JSON repaired and parsed successfully")
                    return parsed
                except Exception as repair_error:
                    print(f"   Repair failed: {repair_error}")
                    
                    # Last resort: try to extract subset with matching braces
                    try:
                        depth = 0
                        start = -1
                        for i, char in enumerate(text_response):
                            if char == '{':
                                if depth == 0:
                                    start = i
                                depth += 1
                            elif char == '}':
                                depth -= 1
                                if depth == 0 and start != -1:
                                    json_str = text_response[start:i+1]
                                    repaired = _repair_json(json_str)
                                    parsed = json.loads(repaired)
                                    print(f"   ✅ Extracted and repaired JSON subset")
                                    return parsed
                    except Exception as subset_error:
                        print(f"   Subset extraction failed: {subset_error}")
                
                raise
            
            # Validate required fields are present
            if isinstance(parsed, dict) and len(parsed) > 0:
                return parsed
            
            # If empty dict, retry
            raise json.JSONDecodeError("Empty JSON object", text_response, 0)
            
        except json.JSONDecodeError as e:
            print(f"⚠️ JSON parse error (attempt {attempt + 1}/{max_retries}): {str(e)[:100]}")
            if attempt < max_retries - 1:
                # Retry with stronger instruction and example
                json_prompt += f"\n\nERROR: Your previous response was not valid JSON. Fix: {str(e)[:100]}"
                continue
            else:
                # Return partial parse as fallback
                partial = _attempt_partial_parse(text_response) if 'text_response' in locals() else {}
                print(f"⚠️ Using partial parse fallback: {partial}")
                return {
                    "error": f"JSON parsing failed: {str(e)[:200]}",
                    "raw_response": text_response[:500] if 'text_response' in locals() else "No response",
                    "partial_parse": partial,
                    "_fallback": True
                }
        except Exception as e:
            print(f"⚠️ LLM request error (attempt {attempt + 1}/{max_retries}): {str(e)}")
            if attempt < max_retries - 1:
                continue
            return {
                "error": f"LLM request failed: {str(e)}",
                "response": None
            }
    
    return {"error": "Max retries exceeded", "response": None}

def _repair_json(text: str) -> str:
    """
    Aggressive JSON repair for phi3 and other models that generate malformed JSON.
    Handles missing commas, trailing commas, unescaped characters, etc.
    """
    # Step 1: Extract the JSON object
    start = text.find('{')
    end = text.rfind('}')
    if start == -1 or end == -1 or end <= start:
        return text
    
    json_str = text[start:end+1]
    
    # Step 2: Remove comments
    json_str = re.sub(r'//.*?\n', '\n', json_str)
    json_str = re.sub(r'/\*.*?\*/', '', json_str, flags=re.DOTALL)
    
    # Step 3: Fix single quotes to double quotes
    json_str = re.sub(r"'([^']*)'", r'"\1"', json_str)
    
    # Step 4: Fix unescaped newlines and tabs in strings
    # First, protect already escaped characters
    json_str = json_str.replace('\\\\', '\x00ESCAPED_BACKSLASH\x00')
    json_str = json_str.replace('\\"', '\x00ESCAPED_QUOTE\x00')
    
    # Now fix unescaped characters within strings
    # This is complex - we'll use a simpler approach: remove newlines between quotes
    result = []
    in_string = False
    i = 0
    while i < len(json_str):
        char = json_str[i]
        if char == '"' and (i == 0 or json_str[i-1] != '\\'):
            in_string = not in_string
            result.append(char)
        elif in_string and char in '\n\r\t':
            result.append(' ')  # Replace with space
        else:
            result.append(char)
        i += 1
    
    json_str = ''.join(result)
    
    # Restore escaped characters
    json_str = json_str.replace('\x00ESCAPED_BACKSLASH\x00', '\\\\')
    json_str = json_str.replace('\x00ESCAPED_QUOTE\x00', '\\"')
    
    # Step 5: Fix missing commas between properties
    # Pattern: "value"  "key": or "value"  { or "value"  [
    json_str = re.sub(r'"\s+"', '", "', json_str)
    json_str = re.sub(r'"\s+\{', '", {', json_str)
    json_str = re.sub(r'"\s+\[', '", [', json_str)
    json_str = re.sub(r'\}\s*"', '}, "', json_str)
    json_str = re.sub(r'\]\s*"', '], "', json_str)
    json_str = re.sub(r'\}\s*\{', '}, {', json_str)
    json_str = re.sub(r'\]\s*\[', '], [', json_str)
    json_str = re.sub(r'\}\s*\[', '}, [', json_str)
    json_str = re.sub(r'\]\s*\{', '], {', json_str)
    
    # Step 6: Fix trailing commas
    json_str = re.sub(r',\s*}', '}', json_str)
    json_str = re.sub(r',\s*]', ']', json_str)
    json_str = re.sub(r',(\s*$)', '', json_str)
    
    # Step 7: Fix missing commas after numbers/booleans/null
    json_str = re.sub(r'(\d)\s*"', r'\1, "', json_str)
    json_str = re.sub(r'(true|false|null)\s*"', r'\1, "', json_str, flags=re.IGNORECASE)
    json_str = re.sub(r'(\d)\s*\{', r'\1, {', json_str)
    json_str = re.sub(r'(true|false|null)\s*\{', r'\1, {', json_str, flags=re.IGNORECASE)
    
    return json_str

def _attempt_partial_parse(text: str) -> dict:
    """
    Attempt to extract partial data from malformed JSON.
    Fallback for when strict parsing fails.
    """
    result = {}
    
    # Try to extract key fields with regex - more flexible patterns
    patterns = {
        "strength_score": r'["\']?strength_score["\']?\s*:\s*(\d+)',
        "core_issues": r'["\']?core_issues["\']?\s*:\s*\[(.*?)\]',
        "defense_strategy": r'["\']?defense_strategy["\']?\s*:\s*["\']([^"\']+)["\']',
        "verdict": r'["\']?verdict["\']?\s*:\s*["\']([^"\']+)["\']',
        "stronger_side": r'["\']?stronger_side["\']?\s*:\s*["\']([^"\']+)["\']',
        "overall_strategy": r'["\']?overall_strategy["\']?\s*:\s*["\']([^"\']+)["\']',
        "winning_narrative": r'["\']?winning_narrative["\']?\s*:\s*["\']([^"\']+)["\']',
    }
    
    for key, pattern in patterns.items():
        match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        if match:
            result[key] = match.group(1).strip()
    
    # Try to extract arrays more carefully
    if 'core_issues' in result:
        # Split by comma and clean up
        issues = result['core_issues']
        issue_list = [i.strip().strip('"\'') for i in issues.split(',') if i.strip()]
        result['core_issues'] = issue_list
    
    return result

def _ask_groq_json(prompt: str, max_retries: int = 3) -> dict:
    """
    Query Groq API and return structured JSON response.
    Groq models (especially Llama 3) are better at following JSON instructions.
    """
    json_prompt = prompt + """

CRITICAL: Respond with ONLY a valid JSON object. No markdown, no extra text.
Ensure proper JSON syntax with double quotes and no trailing commas.
"""
    
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    
    for attempt in range(max_retries):
        try:
            data = {
                "model": GROQ_MODEL,
                "messages": [
                    {"role": "system", "content": "You are a legal assistant. Always respond with valid JSON only."},
                    {"role": "user", "content": json_prompt}
                ],
                "temperature": 0.1,  # Low temperature for consistent JSON
                "max_tokens": 4000,
                "response_format": {"type": "json_object"}  # Native JSON mode if supported
            }
            
            response = requests.post(GROQ_API_URL, headers=headers, json=data, timeout=60)
            response.raise_for_status()
            
            result = response.json()
            text_response = result["choices"][0]["message"]["content"]
            
            # Clean and parse JSON
            text_response = text_response.strip()
            
            # Remove markdown code blocks if present
            json_match = re.search(r'```(?:json)?\s*(.*?)\s*```', text_response, re.DOTALL)
            if json_match:
                text_response = json_match.group(1).strip()
            
            # Find JSON boundaries
            start_idx = text_response.find('{')
            end_idx = text_response.rfind('}')
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                text_response = text_response[start_idx:end_idx+1]
            
            # Parse JSON
            parsed = json.loads(text_response)
            
            if isinstance(parsed, dict) and len(parsed) > 0:
                return parsed
            
            raise json.JSONDecodeError("Empty JSON object", text_response, 0)
            
        except json.JSONDecodeError as e:
            print(f"⚠️ Groq JSON parse error (attempt {attempt + 1}): {str(e)[:100]}")
            if attempt < max_retries - 1:
                continue
            # Try repair as fallback
            try:
                repaired = _repair_json(text_response)
                parsed = json.loads(repaired)
                return parsed
            except:
                return {
                    "error": f"JSON parsing failed: {str(e)[:200]}",
                    "raw_response": text_response[:500],
                    "_fallback": True
                }
        except requests.exceptions.HTTPError as e:
            error_msg = f"Groq API HTTP {response.status_code}"
            if response.status_code == 401:
                error_msg = "Invalid Groq API key"
            elif response.status_code == 429:
                error_msg = "Groq rate limit exceeded"
            return {"error": error_msg, "_fallback": True}
        except Exception as e:
            print(f"⚠️ Groq API error: {str(e)}")
            if attempt < max_retries - 1:
                continue
            return {"error": f"Groq API failed: {str(e)}", "_fallback": True}
    
    return {"error": "Max retries exceeded with Groq API", "_fallback": True}

def ask_llm_simple(prompt: str) -> str:
    """
    Simple text-based LLM query without JSON formatting.
    Supports both Ollama and Groq API.
    """
    # Use Groq if available and USE_LOCAL is False
    if not USE_LOCAL and GROQ_API_KEY:
        return _ask_groq_text(prompt)
    
    # Fall back to Ollama
    if USE_LOCAL:
        try:
            response = requests.post(
                OLLAMA_URL,
                json={
                    "model": LOCAL_MODEL,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=120
            )
            return response.json().get("response", "⚠️ No response")
        except Exception as e:
            return f"⚠️ Error: {str(e)}"
    
    return "LLM disabled. Set USE_LOCAL=true or set GROQ_API_KEY."
