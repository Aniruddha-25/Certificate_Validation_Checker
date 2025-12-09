"""
Populate MongoDB with sample certificate data for testing.
Run this script once to initialize the database with test certificates.
"""

from pymongo import MongoClient
from datetime import datetime, timedelta
import json
import os

def populate_database():
    """Insert sample certificate data into MongoDB."""
    
    # MongoDB connection
    MONGODB_URI = "mongodb://localhost:27017"
    MONGODB_DB = "certificates_db"
    
    client = MongoClient(MONGODB_URI)
    db = client[MONGODB_DB]
    certs_collection = db.certificates
    
    # Clear existing data
    certs_collection.delete_many({})
    print("✓ Cleared existing certificate data\n")
    
    # Sample certificates with realistic dates
    now = datetime.now()
    sample_certificates = [
        {
            "domain": "example.com",
            "start_date": now - timedelta(days=730),
            "expires_on": now + timedelta(days=1),  # Tomorrow
            "status": "active",
            "issuer": "Let's Encrypt",
            "cert_type": "SSL/TLS",
            "fingerprint": "abc123def456",
            "created_at": now
        },
        {
            "domain": "api.example.com",
            "start_date": now - timedelta(days=730),
            "expires_on": now + timedelta(days=10),  # 10 days
            "status": "active",
            "issuer": "Let's Encrypt",
            "cert_type": "SSL/TLS",
            "fingerprint": "ghi789jkl012",
            "created_at": now
        },
        {
            "domain": "mail.example.com",
            "start_date": now - timedelta(days=730),
            "expires_on": now + timedelta(days=90),  # ~3 months
            "status": "active",
            "issuer": "DigiCert",
            "cert_type": "SSL/TLS",
            "fingerprint": "mno345pqr678",
            "created_at": now
        },
        {
            "domain": "internal.example.com",
            "start_date": now - timedelta(days=730),
            "expires_on": now + timedelta(days=31),  # ~31 days (next month)
            "status": "active",
            "issuer": "Internal CA",
            "cert_type": "Self-Signed",
            "fingerprint": "jkl567mno890",
            "created_at": now
        },
        {
            "domain": "old.example.com",
            "start_date": now - timedelta(days=1460),
            "expires_on": now - timedelta(days=365),  # Expired
            "status": "expired",
            "issuer": "Let's Encrypt",
            "cert_type": "SSL/TLS",
            "fingerprint": "stu901vwx234",
            "created_at": now
        }
    ]
    
    # Insert sample data
    result = certs_collection.insert_many(sample_certificates)
    print(f"✓ Inserted {len(result.inserted_ids)} sample certificates:\n")
    
    for cert in sample_certificates:
        days_until = (cert['expires_on'] - datetime.now()).days
        status_label = f"({days_until} days)" if days_until > 0 else "(EXPIRED)"
        print(f"  • {cert['domain']} - expires {cert['expires_on'].strftime('%Y-%m-%d')} {status_label}")
    
    print("\n✓ Database populated successfully!")
    print("\nYou can now run: python app.py")

if __name__ == '__main__':
    try:
        populate_database()
    except Exception as e:
        print(f"✗ Error: {e}")
        print("\nMake sure MongoDB is running on localhost:27017")
