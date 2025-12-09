"""
Certificate Management CLI
"""

from pymongo import MongoClient
from datetime import datetime, timedelta
import os
import json
from dotenv import load_dotenv

load_dotenv()

# CONFIGURATION

def load_config():
    """Load configuration from JSON file. Prompts user for path or uses default."""
    config_path = input("Config JSON path (or Enter for default): ").strip()
    
    if not config_path:
        config_path = os.path.join(os.path.dirname(__file__), "config", "sample.json")
    
    if not os.path.exists(config_path):
        print(f"Config not found: {config_path}")
        return None
    
    try:
        with open(config_path, 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading config: {e}")
        return None

CONFIG = load_config()
if not CONFIG:
    print("Failed to load config. Exiting.")
    exit(1)

MONGODB_URI = CONFIG.get("mongodb", {}).get("uri", "mongodb://localhost:27017")
MONGODB_DB = CONFIG.get("mongodb", {}).get("database", "certificates_db")
SAMPLE_CERTIFICATES = CONFIG.get("sample_certificates", [])
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# DATABASE

def get_db():
    """Establish connection to MongoDB and return database instance."""
    client = MongoClient(MONGODB_URI)
    return client[MONGODB_DB]

def init_db():
    """Initialize database with collection schema, indexes, and sample data."""
    client = MongoClient(MONGODB_URI)
    db = client[MONGODB_DB]
    certs = db.certificates
    
    try:
        certs.drop()
        db.create_collection(
            "certificates",
            validator={
                "$jsonSchema": {
                    "bsonType": "object",
                    "required": ["domain", "start_date", "expires_on", "status"],
                    "properties": {
                        "domain": {"bsonType": "string"},
                        "start_date": {"bsonType": "date"},
                        "expires_on": {"bsonType": "date"},
                        "status": {"enum": ["active", "expired", "revoked"]},
                        "issuer": {"bsonType": "string"},
                        "cert_type": {"bsonType": "string"},
                        "fingerprint": {"bsonType": "string"},
                        "created_at": {"bsonType": "date"}
                    }
                }
            }
        )
    except:
        pass
    
    certs.create_index("domain")
    certs.create_index("expires_on")
    certs.create_index("status")
    
    sample_data = []
    for cert in SAMPLE_CERTIFICATES:
        sample_data.append({
            "domain": cert.get("domain"),
            "start_date": datetime.strptime(cert.get("start_date"), "%Y-%m-%d") if cert.get("start_date") else datetime.now(),
            "expires_on": datetime.strptime(cert.get("expires_on"), "%Y-%m-%d") if cert.get("expires_on") else datetime.now(),
            "status": cert.get("status", "active"),
            "issuer": cert.get("issuer", "Unknown"),
            "cert_type": cert.get("cert_type", "SSL/TLS"),
            "fingerprint": cert.get("fingerprint", "unknown"),
            "created_at": datetime.now()
        })
    
    certs.delete_many({})
    if sample_data:
        certs.insert_many(sample_data)
    
    print(f"Database ready with {len(sample_data)} certificates\n")

# PREDEFINED QUERIES

def get_week_range(from_date=None):
    """Get the range for 'next week' - from today to 7 days from now."""
    if from_date is None:
        from_date = datetime.now()
    end_date = from_date + timedelta(days=7)
    return (from_date, end_date, f"{from_date.strftime('%b %d')} to {end_date.strftime('%b %d, %Y')}")

def get_month_range(from_date=None):
    """Get the range for 'next month' - entire next month from 1st to last day."""
    if from_date is None:
        from_date = datetime.now()
    
    # Get start of next month
    if from_date.month == 12:
        next_month_start = from_date.replace(year=from_date.year + 1, month=1, day=1)
    else:
        next_month_start = from_date.replace(month=from_date.month + 1, day=1)
    
    # Get end of next month
    if next_month_start.month == 12:
        month_end = next_month_start.replace(year=next_month_start.year + 1, month=1, day=1) - timedelta(days=1)
    else:
        month_end = next_month_start.replace(month=next_month_start.month + 1, day=1) - timedelta(days=1)
    
    return (next_month_start, month_end, f"throughout {next_month_start.strftime('%B %Y')}")

def get_year_range(from_date=None):
    """Get the range for 'next year' - entire next year from Jan 1 to Dec 31."""
    if from_date is None:
        from_date = datetime.now()
    
    next_year_start = from_date.replace(year=from_date.year + 1, month=1, day=1)
    next_year_end = from_date.replace(year=from_date.year + 1, month=12, day=31)
    
    return (next_year_start, next_year_end, f"throughout {next_year_start.year}")

def parse_time_expression(question: str):
    """Parse natural language time expressions and return (start_date, end_date, description) or None."""
    q = question.lower()
    
    # Check for "next week" patterns
    if "next week" in q or "next 7" in q or "coming week" in q:
        start_date, end_date, range_str = get_week_range()
        return (start_date, end_date, f"next week ({range_str})")
    
    # Check for "next month" patterns
    if "next month" in q or "coming month" in q or "following month" in q:
        start_date, end_date, range_str = get_month_range()
        return (start_date, end_date, f"next month ({range_str})")
    
    # Check for "next year" patterns
    if "next year" in q or "coming year" in q or "following year" in q:
        start_date, end_date, range_str = get_year_range()
        return (start_date, end_date, f"next year ({range_str})")
    
    # Check for "tomorrow" patterns
    if "tomorrow" in q or "next day" in q or "following day" in q:
        today = datetime.now()
        tomorrow = today + timedelta(days=1)
        return (today, tomorrow, "tomorrow")
    
    # Check for "this week" patterns
    if "this week" in q or "current week" in q:
        today = datetime.now()
        end_of_week = today + timedelta(days=(6-today.weekday()))  # End of current week
        return (today, end_of_week, "this week")
    
    # Check for "this month" patterns
    if "this month" in q or "current month" in q:
        today = datetime.now()
        # Get end of current month
        if today.month == 12:
            end_of_month = today.replace(year=today.year + 1, month=1, day=1) - timedelta(days=1)
        else:
            end_of_month = today.replace(month=today.month + 1, day=1) - timedelta(days=1)
        return (today, end_of_month, "this month")
    
    # Check for "this year" patterns
    if "this year" in q or "current year" in q:
        today = datetime.now()
        end_of_year = today.replace(month=12, day=31)
        return (today, end_of_year, "this year")
    
    return None

def find_expiring(db, days=30, until_date=None):
    """Find certificates expiring within the specified number of days or until a specific date."""
    now = datetime.now()
    if until_date is None:
        threshold = now + timedelta(days=days)
    else:
        threshold = until_date
    
    return list(db.certificates.find({
        "expires_on": {"$lte": threshold, "$gte": now},
        "status": "active"
    }).sort("expires_on", 1))

def find_expired(db):
    """Retrieve all certificates that have already expired."""
    return list(db.certificates.find({
        "expires_on": {"$lt": datetime.now()}
    }).sort("expires_on", -1))

def find_by_domain(db, domain):
    """Find certificate by domain name."""
    return db.certificates.find_one({"domain": domain})

def get_all_certificates(db):
    """Retrieve all certificates sorted by expiration date."""
    return list(db.certificates.find({}).sort("expires_on", 1))

def get_certificate_names(db):
    """Get list of all certificate domains"""
    certs = list(db.certificates.find({}, {"domain": 1}))
    return [cert.get("domain") for cert in certs]

def get_stats(db):
    """Calculate and return certificate statistics including counts by status."""
    now = datetime.now()
    return {
        "total": db.certificates.count_documents({}),
        "active": db.certificates.count_documents({"status": "active"}),
        "expired": db.certificates.count_documents({"status": "expired"}),
        "expiring_30d": db.certificates.count_documents({
            "expires_on": {"$lte": now + timedelta(days=30), "$gte": now},
            "status": "active"
        })
    }

# CODE GENERATION

def generate_code(question: str) -> str:
    """Generate MongoDB query code from natural language question using Groq API."""
    if not GROQ_API_KEY:
        return None
    
    try:
        # Use direct HTTP call for Groq (free, no extra dependencies)
        import requests
        print("   Using: Groq API (FREE - mixtral-8x7b)")
        
        groq_response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
            json={
                "model": "mixtral-8x7b-32768",
                "messages": [{
                    "role": "user",
                    "content": f"""You are a MongoDB expert. Generate Python code to query certificates.

Schema: db.certificates with fields: domain, start_date, expires_on, status, issuer, cert_type, fingerprint, created_at

User question: {question}

Generate ONLY Python code:
1. Use 'db' variable (initialized)
2. Return: result = list(db.certificates.find(...))
3. No markdown, just code"""
                }],
                "temperature": 0
            },
            timeout=30
        )
        
        if groq_response.status_code == 200:
            code = groq_response.json()["choices"][0]["message"]["content"].strip()
            if code.startswith("```"):
                code = "\n".join(code.split("\n")[1:-1])
            return code
        else:
            raise Exception(f"Groq API error: {groq_response.status_code}")
            
    except Exception as e:
        print(f"Code generation error: {str(e)}")
        return None

def execute_code(code: str, db):
    """Safely execute generated Python code with restricted globals and return results."""
    try:
        safe_globals = {
            "db": db,
            "datetime": datetime,
            "timedelta": timedelta,
            "list": list,
            "dict": dict,
            "str": str,
            "int": int,
        }
        safe_locals = {}
        
        exec(code, safe_globals, safe_locals)
        
        for var in ["result", "results", "certs", "data"]:
            if var in safe_locals:
                data = safe_locals[var]
                return json.loads(json.dumps(data, default=str))
            if var in safe_globals:
                data = safe_globals[var]
                return json.loads(json.dumps(data, default=str))
        
        return []
    except Exception as e:
        print(f"Execution error: {str(e)}")
        return None

# AGENT

class CertificateAgent:
    """Intelligent agent for handling certificate queries using code generation or fallback methods."""
    def __init__(self, api_key=None):
        """Initialize agent with optional API key for code generation capability."""
        self.has_api_key = api_key is not None
    
    def query(self, question: str) -> dict:
        """Process user question and return results using code generation or fallback methods."""
        db = get_db()
        
        if self.has_api_key:
            return self._code_generation(question, db)
        else:
            return self._fallback(question, db)
    
    def _code_generation(self, question: str, db) -> dict:
        """Execute query using LLM-generated MongoDB code."""
        try:
            code = generate_code(question)
            if not code:
                return {"status": "error", "error": "Failed to generate code"}
            
            result = execute_code(code, db)
            if result is None:
                return {"status": "error", "error": "Failed to execute code"}
            
            return {
                "method": "code-generation",
                "code": code,
                "result": result,
                "status": "success"
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def _fallback(self, question: str, db) -> dict:
        """Execute query using predefined keyword-based patterns when LLM is unavailable."""
        q = question.lower()
        
        # Try to parse natural language time expressions first
        time_expr = parse_time_expression(question)
        if time_expr:
            start_date, end_date, time_str = time_expr
            result = find_expiring(db, until_date=end_date)
            result = [r for r in result if r['expires_on'] >= start_date]
            if len(result) == 0:
                response = f"There aren't any certificates expiring {time_str}"
            else:
                cert_word = "certificate" if len(result) == 1 else "certificates"
                response = f"Found {len(result)} {cert_word} expiring {time_str}"
            return {"method": "fallback", "response": response, "result": json.loads(json.dumps(result, default=str)), "status": "success"}
        
        # Expiring/Expired queries with time specifications
        if "expire" in q or "expir" in q or "valid" in q and ("month" in q or "next" in q or "future" in q):
            # Check for already expired
            if "expired" in q or "already" in q:
                result = find_expired(db)
                return {"method": "fallback", "response": f"Found {len(result)} expired certificates", "result": json.loads(json.dumps(result, default=str)), "status": "success"}
            
            # Check for specific time periods
            if "tomorrow" in q or "next day" in q or "1 day" in q:
                result = find_expiring(db, 1)
                return {"method": "fallback", "response": f"Found {len(result)} certificates expiring tomorrow", "result": json.loads(json.dumps(result, default=str)), "status": "success"}
            
            elif "7 day" in q:
                result = find_expiring(db, 7)
                return {"method": "fallback", "response": f"Found {len(result)} certificates expiring in 7 days", "result": json.loads(json.dumps(result, default=str)), "status": "success"}
            
            elif "30" in q or ("month" in q and "next" not in q):
                result = find_expiring(db, 30)
                return {"method": "fallback", "response": f"Found {len(result)} expiring in 30 days", "result": json.loads(json.dumps(result, default=str)), "status": "success"}
            
            elif "60" in q or "2 month" in q or "two month" in q:
                result = find_expiring(db, 60)
                return {"method": "fallback", "response": f"Found {len(result)} expiring in 60 days", "result": json.loads(json.dumps(result, default=str)), "status": "success"}
            
            elif "90" in q or "3 month" in q or "three month" in q:
                result = find_expiring(db, 90)
                return {"method": "fallback", "response": f"Found {len(result)} expiring in 90 days", "result": json.loads(json.dumps(result, default=str)), "status": "success"}
            
            else:
                # Default to 30 days for "expire" without specific time
                result = find_expiring(db, 30)
                return {"method": "fallback", "response": f"Found {len(result)} certificates expiring in 30 days", "result": json.loads(json.dumps(result, default=str)), "status": "success"}
        
        # Statistics queries
        if "statistic" in q or "how many" in q or "count" in q or "total" in q:
            result = get_stats(db)
            return {"method": "fallback", "response": "Certificate Statistics", "result": result, "status": "success"}
        
        # Domain queries
        if "domain" in q or "about" in q or "info" in q:
            words = q.split()
            domain = next((w for w in words if "." in w), None)
            if domain:
                result = find_by_domain(db, domain)
                return {"method": "fallback", "response": f"Certificate for {domain}", "result": json.loads(json.dumps(result, default=str)) if result else None, "status": "success"}
        
        # Check for name/list requests (lowest priority - catch-all)
        if "name" in q or "list" in q or "all" in q or "show" in q:
            result = get_all_certificates(db)
            names = get_certificate_names(db)
            response = f"Found {len(names)} certificates: {', '.join(names)}"
            return {"method": "fallback", "response": response, "result": json.loads(json.dumps(result, default=str)), "status": "success"}
        
        # Default: show all with statistics
        result = get_stats(db)
        return {"method": "fallback", "response": "Showing statistics. Try: 'name', 'expire', 'expired', 'how many', or ask about a domain", "result": result, "status": "success"}

# CLI

def display_result(result: dict):
    """Format and display query results to the user."""
    print("\n" + "-"*70)
    
    if result["status"] == "error":
        print(f"ERROR: {result['error']}")
    else:
        print(f"Method: {result['method']}")
        
        if "response" in result:
            print(f"Response: {result['response']}")
        
        if "code" in result:
            print(f"\nCode:\n{result['code']}")
        
        if result.get("result"):
            print(f"\nResults:")
            if isinstance(result["result"], list):
                if result["result"]:
                    for i, item in enumerate(result["result"], 1):
                        print(f"  [{i}] {json.dumps(item, indent=2, default=str)}")
                else:
                    print("  No results")
            elif isinstance(result["result"], dict):
                for k, v in result["result"].items():
                    print(f"  {k}: {v}")
    
    print("-"*70 + "\n")

def main():
    """Main entry point for the certificate query system CLI."""
    print("\n" + "="*70)
    print("CertEon - Certificate Query System")
    print("="*70 + "\n")
    
    init_db()
    
    if GROQ_API_KEY:
        print("Code generation ENABLED (Groq API)\n")
        agent = CertificateAgent(GROQ_API_KEY)
    else:
        print("Fallback mode (predefined queries)\n")
        print("Tip: Set GROQ_API_KEY environment variable for code generation\n")
        agent = CertificateAgent()
    
    print("Commands: help, stats, list, exit\n")
    
    while True:
        try:
            user_input = input("Question: ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() in ["exit", "quit"]:
                print("\nGoodbye!\n")
                break
            
            elif user_input.lower() == "help":
                print("\nCommands: help, stats, list, exit")
                print("Examples: 'expiring in 30 days?', 'expired?', 'about domain.com?'\n")
            
            elif user_input.lower() == "stats":
                db = get_db()
                stats = get_stats(db)
                print("\n" + "-"*70)
                for k, v in stats.items():
                    print(f"  {k}: {v}")
                print("-"*70 + "\n")
            
            elif user_input.lower() == "list":
                db = get_db()
                certs = list(db.certificates.find({}))
                print("\n" + "-"*70)
                for i, cert in enumerate(certs, 1):
                    print(f"  [{i}] {cert['domain']} ({cert['status']}) - {cert['expires_on']}")
                print("-"*70 + "\n")
            
            else:
                result = agent.query(user_input)
                display_result(result)
        
        except KeyboardInterrupt:
            print("\n\nGoodbye!\n")
            break
        except Exception as e:
            print(f"\nError: {e}\n")

if __name__ == '__main__':
    main()
