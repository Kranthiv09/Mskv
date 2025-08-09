import requests
import sys
import json
import time
from datetime import datetime
from pathlib import Path
import tempfile
import os

class StudyNotesAPITester:
    def __init__(self, base_url="https://7c0e5fde-f820-4f42-be71-c7b1651d6aeb.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.created_notes = []  # Track created notes for cleanup

    def log_test(self, name, success, details=""):
        """Log test results"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name} - PASSED {details}")
        else:
            print(f"❌ {name} - FAILED {details}")
        return success

    def test_health_check(self):
        """Test the root endpoint health check"""
        try:
            response = requests.get(f"{self.api_url}/", timeout=10)
            success = response.status_code == 200
            if success:
                data = response.json()
                expected_message = "StudyNotes API is running"
                success = data.get("message") == expected_message
                details = f"Status: {response.status_code}, Message: {data.get('message', 'N/A')}"
            else:
                details = f"Status: {response.status_code}"
            return self.log_test("Health Check", success, details)
        except Exception as e:
            return self.log_test("Health Check", False, f"Error: {str(e)}")

    def test_get_notes_empty(self):
        """Test getting notes when database is empty"""
        try:
            response = requests.get(f"{self.api_url}/notes", timeout=10)
            success = response.status_code == 200
            if success:
                notes = response.json()
                success = isinstance(notes, list)
                details = f"Status: {response.status_code}, Notes count: {len(notes)}"
            else:
                details = f"Status: {response.status_code}"
            return self.log_test("Get Notes (Empty)", success, details)
        except Exception as e:
            return self.log_test("Get Notes (Empty)", False, f"Error: {str(e)}")

    def create_test_pdf(self):
        """Create a simple test PDF file"""
        try:
            # Create a simple text file that we'll treat as PDF for testing
            content = b"%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n/Pages 2 0 R\n>>\nendobj\n2 0 obj\n<<\n/Type /Pages\n/Kids [3 0 R]\n/Count 1\n>>\nendobj\n3 0 obj\n<<\n/Type /Page\n/Parent 2 0 R\n/MediaBox [0 0 612 792]\n/Contents 4 0 R\n>>\nendobj\n4 0 obj\n<<\n/Length 44\n>>\nstream\nBT\n/F1 12 Tf\n72 720 Td\n(Test PDF Content) Tj\nET\nendstream\nendobj\nxref\n0 5\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n0000000206 00000 n \ntrailer\n<<\n/Size 5\n/Root 1 0 R\n>>\nstartxref\n299\n%%EOF"
            
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
            temp_file.write(content)
            temp_file.close()
            return temp_file.name
        except Exception as e:
            print(f"Error creating test PDF: {e}")
            return None

    def test_file_upload_pdf(self):
        """Test PDF file upload"""
        pdf_path = self.create_test_pdf()
        if not pdf_path:
            return self.log_test("Upload PDF", False, "Could not create test PDF")
        
        try:
            with open(pdf_path, 'rb') as f:
                files = {'file': ('test.pdf', f, 'application/pdf')}
                response = requests.post(f"{self.api_url}/upload", files=files, timeout=30)
            
            success = response.status_code == 200
            if success:
                data = response.json()
                note_id = data.get('note_id')
                if note_id:
                    self.created_notes.append(note_id)
                details = f"Status: {response.status_code}, Note ID: {note_id}, Status: {data.get('status')}"
            else:
                try:
                    error_data = response.json()
                    details = f"Status: {response.status_code}, Error: {error_data.get('detail', 'Unknown error')}"
                except:
                    details = f"Status: {response.status_code}, Response: {response.text[:100]}"
            
            # Cleanup
            os.unlink(pdf_path)
            return self.log_test("Upload PDF", success, details)
        except Exception as e:
            if pdf_path and os.path.exists(pdf_path):
                os.unlink(pdf_path)
            return self.log_test("Upload PDF", False, f"Error: {str(e)}")

    def test_file_upload_invalid_type(self):
        """Test uploading invalid file type"""
        try:
            # Create a text file
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.txt')
            temp_file.write(b"This is a test text file")
            temp_file.close()
            
            with open(temp_file.name, 'rb') as f:
                files = {'file': ('test.txt', f, 'text/plain')}
                response = requests.post(f"{self.api_url}/upload", files=files, timeout=10)
            
            # Should return 400 for invalid file type
            success = response.status_code == 400
            if success:
                data = response.json()
                details = f"Status: {response.status_code}, Error: {data.get('detail', 'N/A')}"
            else:
                details = f"Status: {response.status_code} (Expected 400)"
            
            # Cleanup
            os.unlink(temp_file.name)
            return self.log_test("Upload Invalid File Type", success, details)
        except Exception as e:
            return self.log_test("Upload Invalid File Type", False, f"Error: {str(e)}")

    def test_get_specific_note(self):
        """Test getting a specific note by ID"""
        if not self.created_notes:
            return self.log_test("Get Specific Note", False, "No notes created to test with")
        
        note_id = self.created_notes[0]
        try:
            response = requests.get(f"{self.api_url}/notes/{note_id}", timeout=10)
            success = response.status_code == 200
            if success:
                note = response.json()
                success = note.get('id') == note_id
                details = f"Status: {response.status_code}, Note ID: {note.get('id')}, Title: {note.get('title', 'N/A')}"
            else:
                details = f"Status: {response.status_code}"
            return self.log_test("Get Specific Note", success, details)
        except Exception as e:
            return self.log_test("Get Specific Note", False, f"Error: {str(e)}")

    def test_get_nonexistent_note(self):
        """Test getting a note that doesn't exist"""
        fake_id = "nonexistent-note-id"
        try:
            response = requests.get(f"{self.api_url}/notes/{fake_id}", timeout=10)
            success = response.status_code == 404
            details = f"Status: {response.status_code} (Expected 404)"
            return self.log_test("Get Nonexistent Note", success, details)
        except Exception as e:
            return self.log_test("Get Nonexistent Note", False, f"Error: {str(e)}")

    def test_get_notes_with_data(self):
        """Test getting notes after uploading files"""
        try:
            response = requests.get(f"{self.api_url}/notes", timeout=10)
            success = response.status_code == 200
            if success:
                notes = response.json()
                success = isinstance(notes, list) and len(notes) > 0
                details = f"Status: {response.status_code}, Notes count: {len(notes)}"
                if len(notes) > 0:
                    first_note = notes[0]
                    details += f", First note status: {first_note.get('processing_status', 'N/A')}"
            else:
                details = f"Status: {response.status_code}"
            return self.log_test("Get Notes (With Data)", success, details)
        except Exception as e:
            return self.log_test("Get Notes (With Data)", False, f"Error: {str(e)}")

    def test_delete_note(self):
        """Test deleting a note"""
        if not self.created_notes:
            return self.log_test("Delete Note", False, "No notes created to delete")
        
        note_id = self.created_notes.pop()  # Remove from tracking list
        try:
            response = requests.delete(f"{self.api_url}/notes/{note_id}", timeout=10)
            success = response.status_code == 200
            if success:
                data = response.json()
                details = f"Status: {response.status_code}, Message: {data.get('message', 'N/A')}"
            else:
                details = f"Status: {response.status_code}"
            return self.log_test("Delete Note", success, details)
        except Exception as e:
            return self.log_test("Delete Note", False, f"Error: {str(e)}")

    def test_delete_nonexistent_note(self):
        """Test deleting a note that doesn't exist"""
        fake_id = "nonexistent-note-id"
        try:
            response = requests.delete(f"{self.api_url}/notes/{fake_id}", timeout=10)
            success = response.status_code == 404
            details = f"Status: {response.status_code} (Expected 404)"
            return self.log_test("Delete Nonexistent Note", success, details)
        except Exception as e:
            return self.log_test("Delete Nonexistent Note", False, f"Error: {str(e)}")

    def cleanup_created_notes(self):
        """Clean up any notes created during testing"""
        for note_id in self.created_notes:
            try:
                requests.delete(f"{self.api_url}/notes/{note_id}", timeout=5)
                print(f"🧹 Cleaned up note: {note_id}")
            except:
                pass

    def run_all_tests(self):
        """Run all backend API tests"""
        print("🚀 Starting StudyNotes Backend API Tests")
        print(f"📍 Testing API at: {self.api_url}")
        print("=" * 60)
        
        # Test sequence
        self.test_health_check()
        self.test_get_notes_empty()
        self.test_file_upload_invalid_type()
        self.test_file_upload_pdf()
        
        # Wait a bit for processing
        if self.created_notes:
            print("⏳ Waiting 3 seconds for file processing...")
            time.sleep(3)
        
        self.test_get_notes_with_data()
        self.test_get_specific_note()
        self.test_get_nonexistent_note()
        self.test_delete_note()
        self.test_delete_nonexistent_note()
        
        # Cleanup
        self.cleanup_created_notes()
        
        # Results
        print("=" * 60)
        print(f"📊 Test Results: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All backend tests passed!")
            return 0
        else:
            print("⚠️  Some backend tests failed!")
            return 1

def main():
    tester = StudyNotesAPITester()
    return tester.run_all_tests()

if __name__ == "__main__":
    sys.exit(main())