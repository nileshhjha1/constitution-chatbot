'use client';

import { useState, useEffect, useRef, KeyboardEvent } from 'react';
import axios from 'axios';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  Send,
  Loader2,
  Trash2,
  BookOpen,
  Shield,
  Scale,
  History,
  CheckCircle,
  XCircle,
  AlertCircle
} from 'lucide-react';

interface Message {
  id: string;
  content: string;
  isUser: boolean;
  timestamp: Date;
  sources?: Array<{
    page: string;
    source: string;
    preview: string;
  }>;
}

interface SystemStatus {
  status: string;
  vector_store: string;
  chatbot: string;
  model: string;
}

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: '1',
      content: 'Hello! I am your AI legal assistant specializing in the Indian Constitution and Indian Penal Code (IPC). How can I help you today?',
      isUser: false,
      timestamp: new Date()
    }
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [useHistory, setUseHistory] = useState(true);
  const [sampleQuestions, setSampleQuestions] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // API URL - will be set based on environment
  const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:5000';

  useEffect(() => {
    checkStatus();
    loadSampleQuestions();
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const checkStatus = async () => {
    try {
      const response = await axios.get(`${API_URL}/api/status`);
      setSystemStatus(response.data);
      setError(null);
    } catch (error) {
      console.error('Status check failed:', error);
      setError('Unable to connect to the chatbot service. Please try again later.');
    }
  };

  const loadSampleQuestions = async () => {
    try {
      const response = await axios.get(`${API_URL}/api/sample-questions`);
      setSampleQuestions(response.data.questions);
    } catch (error) {
      console.error('Failed to load sample questions:', error);
      // Default questions
      setSampleQuestions([
        "What is Article 14 of the Indian Constitution?",
        "Explain the fundamental rights in Indian Constitution",
        "What is Section 302 of IPC?",
        "What are the provisions for right to equality?"
      ]);
    }
  };

  const sendMessage = async (message?: string) => {
    const userMessage = message || input.trim();
    if (!userMessage || loading) return;

    if (!message) setInput('');

    // Add user message
    const userMsg: Message = {
      id: Date.now().toString(),
      content: userMessage,
      isUser: true,
      timestamp: new Date()
    };
    setMessages(prev => [...prev, userMsg]);
    setError(null);
    setLoading(true);

    try {
      const response = await axios.post(`${API_URL}/api/chat`, {
        message: userMessage,
        use_history: useHistory,
        session_id: 'user_session'
      });

      const botMsg: Message = {
        id: (Date.now() + 1).toString(),
        content: response.data.response,
        isUser: false,
        timestamp: new Date(),
        sources: response.data.sources
      };

      setMessages(prev => [...prev, botMsg]);
    } catch (error: any) {
      console.error('Chat error:', error);
      setError(error.response?.data?.error || 'Failed to get response. Please try again.');

      const errorMsg: Message = {
        id: (Date.now() + 2).toString(),
        content: 'Sorry, I encountered an error. Please try again or check the system status.',
        isUser: false,
        timestamp: new Date()
      };
      setMessages(prev => [...prev, errorMsg]);
    } finally {
      setLoading(false);
    }
  };

  const clearChat = async () => {
    try {
      await axios.post(`${API_URL}/api/clear`);
      setMessages([
        {
          id: '1',
          content: 'Conversation cleared. How can I help you with legal questions today?',
          isUser: false,
          timestamp: new Date()
        }
      ]);
      setError(null);
    } catch (error) {
      console.error('Failed to clear chat:', error);
      setError('Failed to clear conversation. Please try again.');
    }
  };

  const handleKeyPress = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'initialized':
      case 'ready':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'not_initialized':
      case 'not_ready':
        return <XCircle className="w-4 h-4 text-red-500" />;
      default:
        return <AlertCircle className="w-4 h-4 text-yellow-500" />;
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-blue-50">
      {/* Header */}
      <header className="bg-white shadow-lg">
        <div className="container mx-auto px-4 py-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-4">
              <Scale className="w-10 h-10 text-blue-600" />
              <div>
                <h1 className="text-3xl font-bold text-gray-800">Indian Constitution & IPC Chatbot</h1>
                <p className="text-gray-600">AI-powered legal assistant for Indian law</p>
              </div>
            </div>

            <div className="flex items-center space-x-4">
              <div className="flex items-center space-x-2">
                <div className={`w-3 h-3 rounded-full ${systemStatus?.chatbot === 'ready' ? 'bg-green-500' : 'bg-red-500'}`}></div>
                <span className="text-sm text-gray-600">
                  {systemStatus?.chatbot === 'ready' ? 'Online' : 'Offline'}
                </span>
              </div>
              <button
                onClick={checkStatus}
                className="px-4 py-2 bg-blue-100 text-blue-700 rounded-lg hover:bg-blue-200 transition"
              >
                Refresh Status
              </button>
            </div>
          </div>
        </div>
      </header>

      <div className="container mx-auto px-4 py-8">
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
          {/* Sidebar */}
          <div className="lg:col-span-1 space-y-6">
            {/* System Status */}
            <div className="bg-white rounded-xl shadow-lg p-6">
              <h2 className="text-xl font-bold text-gray-800 mb-4 flex items-center">
                <Shield className="w-5 h-5 mr-2 text-blue-600" />
                System Status
              </h2>

              {systemStatus && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-gray-600">Vector Store</span>
                    <div className="flex items-center">
                      {getStatusIcon(systemStatus.vector_store)}
                      <span className="ml-2 text-sm font-medium capitalize">
                        {systemStatus.vector_store.replace('_', ' ')}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between">
                    <span className="text-gray-600">Chatbot</span>
                    <div className="flex items-center">
                      {getStatusIcon(systemStatus.chatbot)}
                      <span className="ml-2 text-sm font-medium capitalize">
                        {systemStatus.chatbot.replace('_', ' ')}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between">
                    <span className="text-gray-600">AI Model</span>
                    <span className="text-sm font-medium text-blue-600">{systemStatus.model}</span>
                  </div>
                </div>
              )}

              {error && (
                <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-lg">
                  <p className="text-sm text-red-600">{error}</p>
                </div>
              )}
            </div>

            {/* Conversation Controls */}
            <div className="bg-white rounded-xl shadow-lg p-6">
              <h2 className="text-xl font-bold text-gray-800 mb-4 flex items-center">
                <History className="w-5 h-5 mr-2 text-blue-600" />
                Conversation Settings
              </h2>

              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-gray-600">Memory</span>
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input
                      type="checkbox"
                      className="sr-only peer"
                      checked={useHistory}
                      onChange={(e) => setUseHistory(e.target.checked)}
                    />
                    <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
                  </label>
                </div>

                <button
                  onClick={clearChat}
                  className="w-full py-3 bg-red-50 text-red-600 rounded-lg hover:bg-red-100 transition flex items-center justify-center"
                >
                  <Trash2 className="w-4 h-4 mr-2" />
                  Clear Conversation
                </button>
              </div>
            </div>

            {/* Sample Questions */}
            <div className="bg-white rounded-xl shadow-lg p-6">
              <h2 className="text-xl font-bold text-gray-800 mb-4 flex items-center">
                <BookOpen className="w-5 h-5 mr-2 text-blue-600" />
                Sample Questions
              </h2>

              <div className="space-y-3">
                {sampleQuestions.map((question, index) => (
                  <button
                    key={index}
                    onClick={() => sendMessage(question)}
                    disabled={loading}
                    className="w-full text-left p-3 bg-blue-50 hover:bg-blue-100 rounded-lg transition text-sm text-gray-700 disabled:opacity-50"
                  >
                    {question}
                  </button>
                ))}
              </div>
            </div>

            {/* Information */}
            <div className="bg-blue-50 rounded-xl shadow-lg p-6">
              <h3 className="font-bold text-blue-800 mb-2">ℹ️ About this Chatbot</h3>
              <p className="text-sm text-blue-700">
                This AI assistant specializes in Indian Constitution and IPC.
                It uses Pinecone for legal document retrieval and Google Gemini for intelligent responses.
              </p>
            </div>
          </div>

          {/* Main Chat Area */}
          <div className="lg:col-span-3">
            <div className="bg-white rounded-xl shadow-lg overflow-hidden h-[calc(100vh-200px)] flex flex-col">
              {/* Chat Messages */}
              <div className="flex-1 overflow-y-auto p-6">
                {messages.map((message) => (
                  <div
                    key={message.id}
                    className={`mb-6 ${message.isUser ? 'text-right' : 'text-left'}`}
                  >
                    <div className="flex items-start space-x-3">
                      {!message.isUser && (
                        <div className="w-8 h-8 rounded-full bg-blue-100 flex items-center justify-center flex-shrink-0">
                          <Scale className="w-4 h-4 text-blue-600" />
                        </div>
                      )}

                      <div className={`flex-1 ${message.isUser ? 'order-first' : ''}`}>
                        <div
                          className={`inline-block px-4 py-3 rounded-2xl max-w-[80%] ${
                            message.isUser
                              ? 'bg-blue-600 text-white rounded-br-none'
                              : 'bg-gray-100 text-gray-800 rounded-bl-none'
                          }`}
                        >
                          <ReactMarkdown
                            remarkPlugins={[remarkGfm]}
                            className="prose prose-sm max-w-none"
                          >
                            {message.content}
                          </ReactMarkdown>

                          {message.sources && message.sources.length > 0 && (
                            <div className="mt-3 pt-3 border-t border-gray-200">
                              <p className="text-xs font-semibold text-gray-500 mb-2">
                                📚 Legal References ({message.sources.length}):
                              </p>
                              <div className="space-y-2">
                                {message.sources.map((source, idx) => (
                                  <div key={idx} className="text-xs bg-gray-50 p-2 rounded">
                                    <span className="font-medium">Page {source.page}:</span> {source.preview}
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>

                        <div className={`text-xs text-gray-400 mt-1 ${message.isUser ? 'text-right' : 'text-left'}`}>
                          {message.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                        </div>
                      </div>

                      {message.isUser && (
                        <div className="w-8 h-8 rounded-full bg-gray-100 flex items-center justify-center flex-shrink-0">
                          <span className="text-sm font-medium">U</span>
                        </div>
                      )}
                    </div>
                  </div>
                ))}

                {loading && (
                  <div className="flex items-center space-x-3">
                    <div className="w-8 h-8 rounded-full bg-blue-100 flex items-center justify-center">
                      <Scale className="w-4 h-4 text-blue-600" />
                    </div>
                    <div className="bg-gray-100 text-gray-800 px-4 py-3 rounded-2xl rounded-bl-none">
                      <div className="flex items-center space-x-2">
                        <Loader2 className="w-4 h-4 animate-spin" />
                        <span className="text-sm">Analyzing legal documents...</span>
                      </div>
                    </div>
                  </div>
                )}

                <div ref={messagesEndRef} />
              </div>

              {/* Input Area */}
              <div className="border-t border-gray-200 p-6">
                <div className="flex space-x-4">
                  <textarea
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={handleKeyPress}
                    placeholder="Ask about Indian Constitution or IPC (e.g., What is Article 14?)"
                    className="flex-1 border border-gray-300 rounded-xl px-4 py-3 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none"
                    rows={3}
                    disabled={loading}
                  />

                  <button
                    onClick={() => sendMessage()}
                    disabled={loading || !input.trim()}
                    className="px-6 py-3 bg-blue-600 text-white rounded-xl hover:bg-blue-700 transition disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center"
                  >
                    {loading ? (
                      <Loader2 className="w-5 h-5 animate-spin" />
                    ) : (
                      <>
                        <Send className="w-5 h-5 mr-2" />
                        Send
                      </>
                    )}
                  </button>
                </div>

                <div className="mt-3 flex items-center justify-between">
                  <div className="text-sm text-gray-500">
                    Press Enter to send, Shift+Enter for new line
                  </div>

                  <div className="text-sm text-gray-500">
                    Memory: {useHistory ? 'Enabled' : 'Disabled'}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Footer */}
      <footer className="bg-white border-t border-gray-200 py-6">
        <div className="container mx-auto px-4 text-center text-gray-600 text-sm">
          <p>© 2024 Indian Constitution & IPC Chatbot. For educational purposes only.</p>
          <p className="mt-2">This is not a substitute for professional legal advice.</p>
        </div>
      </footer>
    </div>
  );
}