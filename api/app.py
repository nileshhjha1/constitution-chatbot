# api/app.py
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import sys
import json
import logging
from datetime import datetime
from dotenv import load_dotenv

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global chatbot instance
_chatbot = None


@app.route('/')
def home():
    """Home endpoint"""
    return jsonify({
        "status": "active",
        "service": "Indian Constitution & IPC Chatbot API",
        "version": "1.0.0",
        "endpoints": {
            "/api/chat": "POST - Send chat message",
            "/api/status": "GET - Check system status",
            "/api/clear": "POST - Clear conversation history",
            "/api/health": "GET - Health check"
        }
    })


@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "environment": os.getenv("ENVIRONMENT", "development")
    })


@app.route('/api/status', methods=['GET'])
def status():
    """Check system status"""
    try:
        # Try to import and initialize chatbot
        from chatbot import get_chatbot
        from vector_store import VectorStoreManager

        vector_manager = VectorStoreManager()
        vector_status = vector_manager.check_index_exists()

        global _chatbot
        chatbot_status = False

        if _chatbot is None:
            try:
                _chatbot = get_chatbot()
                chatbot_status = _chatbot.initialize_qa_chain()
            except Exception as e:
                logger.error(f"Chatbot init error: {e}")
                chatbot_status = False

        return jsonify({
            "status": "ok",
            "vector_store": "initialized" if vector_status else "not_initialized",
            "chatbot": "ready" if chatbot_status else "not_ready",
            "model": "gemini-2.0-flash" if chatbot_status else "not_available",
            "memory": "enabled"
        })
    except Exception as e:
        logger.error(f"Status check error: {e}")
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500


@app.route('/api/chat', methods=['POST'])
def chat():
    """Handle chat messages"""
    try:
        data = request.json

        if not data or 'message' not in data:
            return jsonify({"error": "No message provided"}), 400

        message = data['message'].strip()
        if not message:
            return jsonify({"error": "Message cannot be empty"}), 400

        use_history = data.get('use_history', True)
        session_id = data.get('session_id', 'default')

        # Import here to avoid circular imports
        from chatbot import get_chatbot

        global _chatbot
        if _chatbot is None:
            _chatbot = get_chatbot()

        # Initialize chatbot if needed
        if not _chatbot._initialized:
            success = _chatbot.initialize_qa_chain()
            if not success:
                return jsonify({
                    "error": "Chatbot initialization failed",
                    "message": "Please check your API keys and try again"
                }), 503

        # Process query
        response = _chatbot.query(message, use_history=use_history)

        # Format response
        sources_info = []
        if response.get('source_documents'):
            sources_info = [
                {
                    "page": doc.metadata.get('page', 'N/A'),
                    "source": doc.metadata.get('source', 'Unknown'),
                    "preview": doc.page_content[:200] + "..." if len(doc.page_content) > 200 else doc.page_content
                }
                for doc in response['source_documents'][:3]  # Limit to 3 sources
            ]

        return jsonify({
            "response": response['answer'],
            "sources": sources_info,
            "sources_count": len(response.get('source_documents', [])),
            "has_sources": len(response.get('source_documents', [])) > 0,
            "session_id": session_id,
            "timestamp": datetime.now().isoformat()
        })

    except Exception as e:
        logger.error(f"Chat error: {e}")
        return jsonify({
            "error": "Internal server error",
            "message": str(e)
        }), 500


@app.route('/api/clear', methods=['POST'])
def clear_history():
    """Clear conversation history"""
    try:
        global _chatbot
        if _chatbot is not None:
            _chatbot.clear_conversation_history()

        return jsonify({
            "status": "success",
            "message": "Conversation history cleared"
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/sample-questions', methods=['GET'])
def sample_questions():
    """Get sample questions"""
    questions = [
        "What is Article 14 of the Indian Constitution?",
        "Explain the fundamental rights in Indian Constitution",
        "What is Section 302 of IPC?",
        "What are the provisions for right to equality?",
        "Explain the punishment for theft under IPC",
        "What is Article 21 of Indian Constitution?",
        "Explain the concept of habeas corpus",
        "What are directive principles of state policy?",
        "What is Section 420 of IPC?",
        "Explain the right to freedom of speech and expression"
    ]
    return jsonify({"questions": questions})


# For Vercel serverless functions
@app.route('/favicon.ico')
def favicon():
    return '', 204


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)