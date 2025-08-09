from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException, status
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
from datetime import datetime
import aiofiles
import PyPDF2
from docx import Document
import io
import magic
from emergentintegrations.llm.chat import LlmChat, UserMessage, FileContentWithMimeType, ChatError
import asyncio


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Create uploads directory
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

# Gemini AI setup
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')

# Define Models
class Note(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    filename: str
    file_type: str
    bullet_points: List[str] = []
    qa_pairs: List[dict] = []  # [{"question": "...", "answer": "..."}]
    content_preview: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)
    processing_status: str = "processing"  # processing, completed, failed

class NoteCreate(BaseModel):
    title: str
    filename: str
    file_type: str

class FileUploadResponse(BaseModel):
    message: str
    note_id: str
    status: str

# Helper Functions
async def extract_text_from_pdf(file_content: bytes) -> str:
    """Extract text from PDF file"""
    try:
        pdf_file = io.BytesIO(file_content)
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
        return text.strip()
    except Exception as e:
        logging.error(f"Error extracting PDF text: {e}")
        return ""

async def extract_text_from_docx(file_content: bytes) -> str:
    """Extract text from DOCX file"""
    try:
        docx_file = io.BytesIO(file_content)
        doc = Document(docx_file)
        text = ""
        for paragraph in doc.paragraphs:
            text += paragraph.text + "\n"
        return text.strip()
    except Exception as e:
        logging.error(f"Error extracting DOCX text: {e}")
        return ""

async def process_with_gemini(content: str, file_path: str = None, is_video: bool = False) -> dict:
    """Process content with Gemini AI to generate notes"""
    try:
        chat = LlmChat(
            api_key=GEMINI_API_KEY,
            session_id=f"note-generation-{uuid.uuid4()}",
            system_message="You are an expert educational assistant that helps students create comprehensive study notes from various content sources."
        ).with_model("gemini", "gemini-2.0-flash")

        if is_video and file_path:
            # Process video file directly with Gemini
            video_file = FileContentWithMimeType(
                file_path=file_path,
                mime_type="video/mp4"
            )
            
            prompt = """Analyze this video and create comprehensive study notes in the following format:

BULLET_POINTS:
• [Key concept 1 with brief explanation]
• [Key concept 2 with brief explanation]
• [Key concept 3 with brief explanation]
• [Continue for all major concepts covered]

Q&A_PAIRS:
Q: [Important question about the content]
A: [Clear, concise answer]

Q: [Another important question]
A: [Clear, concise answer]

[Continue with 5-8 Q&A pairs covering the main topics]

Focus on extracting the most important educational content, concepts, and facts that a student would need to remember for studying."""

            user_message = UserMessage(
                text=prompt,
                file_contents=[video_file]
            )
        else:
            # Process text content
            prompt = f"""Create comprehensive study notes from the following content:

{content}

Please format your response exactly as follows:

BULLET_POINTS:
• [Key concept 1 with brief explanation]
• [Key concept 2 with brief explanation]
• [Key concept 3 with brief explanation]
• [Continue for all major concepts covered]

Q&A_PAIRS:
Q: [Important question about the content]
A: [Clear, concise answer]

Q: [Another important question]
A: [Clear, concise answer]

[Continue with 5-8 Q&A pairs covering the main topics]

Focus on extracting the most important educational content, concepts, and facts that a student would need to remember for studying."""

            user_message = UserMessage(text=prompt)

        response = await chat.send_message(user_message)
        
        # Parse response to extract bullet points and Q&A
        response_text = str(response)
        bullet_points = []
        qa_pairs = []
        
        # Split response into sections
        if "BULLET_POINTS:" in response_text and "Q&A_PAIRS:" in response_text:
            parts = response_text.split("Q&A_PAIRS:")
            bullet_section = parts[0].replace("BULLET_POINTS:", "").strip()
            qa_section = parts[1].strip()
            
            # Extract bullet points
            for line in bullet_section.split('\n'):
                line = line.strip()
                if line.startswith('•') or line.startswith('-'):
                    bullet_points.append(line.lstrip('•-').strip())
            
            # Extract Q&A pairs
            qa_lines = qa_section.split('\n')
            current_q = None
            for line in qa_lines:
                line = line.strip()
                if line.startswith('Q:'):
                    current_q = line[2:].strip()
                elif line.startswith('A:') and current_q:
                    qa_pairs.append({
                        "question": current_q,
                        "answer": line[2:].strip()
                    })
                    current_q = None
        else:
            # Fallback parsing
            lines = response_text.split('\n')
            for line in lines:
                line = line.strip()
                if line.startswith('•') or line.startswith('-'):
                    bullet_points.append(line.lstrip('•-').strip())
        
        return {
            "bullet_points": bullet_points[:10],  # Limit to 10 bullet points
            "qa_pairs": qa_pairs[:8],  # Limit to 8 Q&A pairs
            "content_preview": content[:200] + "..." if len(content) > 200 else content
        }
        
    except ChatError as e:
        logging.error(f"Gemini processing error: {e}")
        return {
            "bullet_points": ["Error processing content with AI"],
            "qa_pairs": [{"question": "Processing Error", "answer": "Failed to generate notes"}],
            "content_preview": "Error occurred during processing"
        }

async def process_file_async(note_id: str, file_path: str, file_type: str):
    """Background task to process uploaded file"""
    try:
        if file_type == "video/mp4":
            # Process video with Gemini
            result = await process_with_gemini("", file_path, is_video=True)
        else:
            # Read and extract text from document
            async with aiofiles.open(file_path, 'rb') as f:
                file_content = await f.read()
            
            if file_type == "application/pdf":
                text_content = await extract_text_from_pdf(file_content)
            elif file_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
                text_content = await extract_text_from_docx(file_content)
            else:
                text_content = "Unsupported file type"
            
            result = await process_with_gemini(text_content)
        
        # Update note in database
        await db.notes.update_one(
            {"id": note_id},
            {
                "$set": {
                    "bullet_points": result["bullet_points"],
                    "qa_pairs": result["qa_pairs"],
                    "content_preview": result["content_preview"],
                    "processing_status": "completed"
                }
            }
        )
        
    except Exception as e:
        logging.error(f"Error processing file: {e}")
        await db.notes.update_one(
            {"id": note_id},
            {"$set": {"processing_status": "failed"}}
        )

# API Routes
@api_router.post("/upload", response_model=FileUploadResponse)
async def upload_file(file: UploadFile = File(...)):
    """Upload and process file for note generation"""
    
    # Validate file type
    allowed_types = [
        "video/mp4",
        "application/pdf", 
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    ]
    
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Only MP4 videos, PDF and DOCX files are supported"
        )
    
    # Generate unique filename
    file_extension = Path(file.filename).suffix
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = UPLOAD_DIR / unique_filename
    
    try:
        # Save file
        async with aiofiles.open(file_path, 'wb') as f:
            content = await file.read()
            await f.write(content)
        
        # Create note record
        note = Note(
            title=file.filename,
            filename=unique_filename,
            file_type=file.content_type,
            processing_status="processing"
        )
        
        # Save to database
        await db.notes.insert_one(note.dict())
        
        # Start background processing
        asyncio.create_task(process_file_async(note.id, str(file_path), file.content_type))
        
        return FileUploadResponse(
            message="File uploaded successfully. Processing in progress.",
            note_id=note.id,
            status="processing"
        )
        
    except Exception as e:
        logging.error(f"Upload error: {e}")
        raise HTTPException(status_code=500, detail="Failed to process file")

@api_router.get("/notes", response_model=List[Note])
async def get_notes():
    """Get all notes"""
    notes = await db.notes.find().sort("created_at", -1).to_list(1000)
    return [Note(**note) for note in notes]

@api_router.get("/notes/{note_id}", response_model=Note)
async def get_note(note_id: str):
    """Get specific note by ID"""
    note = await db.notes.find_one({"id": note_id})
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    return Note(**note)

@api_router.delete("/notes/{note_id}")
async def delete_note(note_id: str):
    """Delete a note"""
    result = await db.notes.delete_one({"id": note_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Note not found")
    return {"message": "Note deleted successfully"}

@api_router.get("/")
async def root():
    return {"message": "StudyNotes API is running"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()