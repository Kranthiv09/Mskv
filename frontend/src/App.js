import React, { useState, useEffect } from 'react';
import './App.css';
import { Upload, FileText, Video, Trash2, Loader, BookOpen, MessageSquare } from 'lucide-react';
import { Button } from './components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from './components/ui/card';
import { Badge } from './components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './components/ui/tabs';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

function App() {
  const [notes, setNotes] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);

  useEffect(() => {
    fetchNotes();
  }, []);

  const fetchNotes = async () => {
    try {
      const response = await fetch(`${API}/notes`);
      const notesData = await response.json();
      setNotes(notesData);
    } catch (error) {
      console.error('Error fetching notes:', error);
    }
  };

  const handleFileUpload = async (files) => {
    if (!files || files.length === 0) return;
    
    const file = files[0];
    const formData = new FormData();
    formData.append('file', file);
    
    setUploading(true);
    
    try {
      const response = await fetch(`${API}/upload`, {
        method: 'POST',
        body: formData,
      });
      
      if (response.ok) {
        const result = await response.json();
        console.log('Upload successful:', result);
        // Refresh notes list
        setTimeout(() => {
          fetchNotes();
        }, 2000); // Give some time for processing
      } else {
        throw new Error('Upload failed');
      }
    } catch (error) {
      console.error('Upload error:', error);
      alert('Failed to upload file. Please try again.');
    } finally {
      setUploading(false);
    }
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileUpload(e.dataTransfer.files);
    }
  };

  const handleFileInput = (e) => {
    if (e.target.files && e.target.files[0]) {
      handleFileUpload(e.target.files);
    }
  };

  const deleteNote = async (noteId) => {
    try {
      const response = await fetch(`${API}/notes/${noteId}`, {
        method: 'DELETE',
      });
      
      if (response.ok) {
        setNotes(notes.filter(note => note.id !== noteId));
      }
    } catch (error) {
      console.error('Error deleting note:', error);
    }
  };

  const getFileIcon = (fileType) => {
    if (fileType.includes('video')) {
      return <Video className="w-5 h-5" />;
    } else {
      return <FileText className="w-5 h-5" />;
    }
  };

  const getStatusBadge = (status) => {
    switch (status) {
      case 'completed':
        return <Badge variant="default" className="bg-green-500">Completed</Badge>;
      case 'processing':
        return <Badge variant="outline" className="bg-yellow-500 text-white">Processing</Badge>;
      case 'failed':
        return <Badge variant="destructive">Failed</Badge>;
      default:
        return <Badge variant="secondary">Unknown</Badge>;
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-100">
      {/* Header */}
      <header className="bg-white/80 backdrop-blur-sm border-b border-slate-200 sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex items-center space-x-3">
            <div className="p-2 bg-gradient-to-r from-blue-500 to-indigo-600 rounded-lg">
              <BookOpen className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-slate-900">StudyNotes</h1>
              <p className="text-sm text-slate-600">AI-powered note generation from videos and documents</p>
            </div>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Upload Section */}
        <div className="mb-8">
          <Card className="border-2 border-dashed border-slate-300 hover:border-blue-400 transition-colors">
            <CardContent className="p-8">
              <div
                className={`text-center ${dragActive ? 'bg-blue-50' : ''} rounded-lg p-8 transition-colors`}
                onDragEnter={handleDrag}
                onDragLeave={handleDrag}
                onDragOver={handleDrag}
                onDrop={handleDrop}
              >
                <div className="flex flex-col items-center space-y-4">
                  <div className="p-4 bg-blue-100 rounded-full">
                    <Upload className="w-8 h-8 text-blue-600" />
                  </div>
                  <div>
                    <h3 className="text-xl font-semibold text-slate-900 mb-2">
                      Upload Your Study Material
                    </h3>
                    <p className="text-slate-600 mb-4">
                      Drop your files here or click to browse. Supports MP4 videos, PDF, and DOCX files.
                    </p>
                    <input
                      type="file"
                      onChange={handleFileInput}
                      accept=".mp4,.pdf,.docx"
                      className="hidden"
                      id="file-upload"
                      disabled={uploading}
                    />
                    <label htmlFor="file-upload">
                      <Button 
                        className="bg-gradient-to-r from-blue-600 to-indigo-700 hover:from-blue-700 hover:to-indigo-800 text-white px-6 py-2"
                        disabled={uploading}
                      >
                        {uploading ? (
                          <>
                            <Loader className="w-4 h-4 mr-2 animate-spin" />
                            Processing...
                          </>
                        ) : (
                          <>
                            <Upload className="w-4 h-4 mr-2" />
                            Choose File
                          </>
                        )}
                      </Button>
                    </label>
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Notes Grid */}
        <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {notes.map((note) => (
            <Card key={note.id} className="hover:shadow-lg transition-shadow bg-white/60 backdrop-blur-sm">
              <CardHeader className="pb-3">
                <div className="flex items-start justify-between">
                  <div className="flex items-center space-x-2">
                    {getFileIcon(note.file_type)}
                    <CardTitle className="text-lg font-semibold text-slate-900 truncate">
                      {note.title}
                    </CardTitle>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => deleteNote(note.id)}
                    className="text-red-500 hover:text-red-700 hover:bg-red-50"
                  >
                    <Trash2 className="w-4 h-4" />
                  </Button>
                </div>
                <div className="flex justify-between items-center">
                  {getStatusBadge(note.processing_status)}
                  <span className="text-xs text-slate-500">
                    {new Date(note.created_at).toLocaleDateString()}
                  </span>
                </div>
              </CardHeader>
              
              {note.processing_status === 'completed' && (
                <CardContent className="pt-0">
                  <Tabs defaultValue="bullet-points" className="w-full">
                    <TabsList className="grid w-full grid-cols-2 mb-4">
                      <TabsTrigger value="bullet-points" className="text-xs">
                        <FileText className="w-3 h-3 mr-1" />
                        Key Points
                      </TabsTrigger>
                      <TabsTrigger value="qa" className="text-xs">
                        <MessageSquare className="w-3 h-3 mr-1" />
                        Q&A
                      </TabsTrigger>
                    </TabsList>
                    
                    <TabsContent value="bullet-points" className="mt-0">
                      <div className="space-y-2 max-h-48 overflow-y-auto">
                        {note.bullet_points.map((point, index) => (
                          <div key={index} className="flex items-start space-x-2">
                            <div className="w-1.5 h-1.5 bg-blue-500 rounded-full mt-2 flex-shrink-0" />
                            <p className="text-sm text-slate-700 leading-relaxed">{point}</p>
                          </div>
                        ))}
                      </div>
                    </TabsContent>
                    
                    <TabsContent value="qa" className="mt-0">
                      <div className="space-y-3 max-h-48 overflow-y-auto">
                        {note.qa_pairs.map((qa, index) => (
                          <div key={index} className="border-l-2 border-blue-200 pl-3">
                            <p className="text-sm font-medium text-slate-800 mb-1">
                              Q: {qa.question}
                            </p>
                            <p className="text-sm text-slate-600">
                              A: {qa.answer}
                            </p>
                          </div>
                        ))}
                      </div>
                    </TabsContent>
                  </Tabs>
                </CardContent>
              )}
              
              {note.processing_status === 'processing' && (
                <CardContent className="pt-0">
                  <div className="flex items-center justify-center py-8">
                    <Loader className="w-6 h-6 animate-spin text-blue-500 mr-2" />
                    <span className="text-slate-600">Generating notes...</span>
                  </div>
                </CardContent>
              )}
              
              {note.processing_status === 'failed' && (
                <CardContent className="pt-0">
                  <div className="text-center py-8">
                    <p className="text-red-500">Failed to process file</p>
                  </div>
                </CardContent>
              )}
            </Card>
          ))}
        </div>

        {notes.length === 0 && (
          <div className="text-center py-12">
            <div className="p-4 bg-slate-100 rounded-full w-16 h-16 mx-auto mb-4">
              <FileText className="w-8 h-8 text-slate-400 mx-auto mt-2" />
            </div>
            <h3 className="text-xl font-semibold text-slate-900 mb-2">No notes yet</h3>
            <p className="text-slate-600">Upload your first file to get started with AI-generated notes!</p>
          </div>
        )}
      </main>
    </div>
  );
}

export default App;