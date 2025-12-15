# api/chatbot.py
import os
import time
import re
import json
from typing import List, Dict, Any
from dotenv import load_dotenv
import logging
import google.generativeai as genai
from langchain.memory import ConversationBufferWindowMemory

# Load environment variables
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global chatbot instance
_chatbot_instance = None


def get_chatbot():
    """Get or create chatbot instance (singleton pattern)"""
    global _chatbot_instance
    if _chatbot_instance is None:
        logger.info("Creating new ConstitutionChatbot instance...")
        _chatbot_instance = ConstitutionChatbot()
    return _chatbot_instance


class ConversationMemory:
    """Manages conversation history for the chatbot"""

    def __init__(self, max_history=10):
        self.memory = ConversationBufferWindowMemory(
            k=max_history,
            memory_key="chat_history",
            return_messages=True
        )

    def add_to_history(self, user_input: str, assistant_response: str):
        """Add a conversation turn to memory"""
        try:
            self.memory.save_context(
                {"input": user_input},
                {"output": assistant_response}
            )
        except Exception as e:
            logger.error(f"Error saving to history: {e}")

    def get_history(self) -> str:
        """Get conversation history as formatted string"""
        try:
            memory_dict = self.memory.load_memory_variables({})
            chat_history = memory_dict.get("chat_history", [])

            history_text = []
            for i in range(0, len(chat_history), 2):
                if i + 1 < len(chat_history):
                    human_msg = chat_history[i].content
                    ai_msg = chat_history[i + 1].content
                    history_text.append(f"Human: {human_msg}")
                    history_text.append(f"Assistant: {ai_msg}")

            return "\n".join(history_text[-10:])  # Return last 5 exchanges
        except Exception as e:
            logger.error(f"Error getting history: {e}")
            return ""

    def get_formatted_history_for_prompt(self) -> str:
        """Get formatted history for inclusion in prompts"""
        history = self.get_history()
        if history:
            return f"\n\n**CONVERSATION HISTORY:**\n{history}\n"
        return ""

    def clear_history(self):
        """Clear conversation history"""
        self.memory.clear()
        logger.info("Conversation history cleared")


class SmartLegalChatbot:
    """Smart chatbot that uses Pinecone RAG when possible, otherwise uses Gemini directly"""

    def __init__(self):
        self.client = None
        self.model_name = "gemini-2.0-flash"
        self._initialized = False
        self.last_call_time = 0
        self.min_call_interval = 1.0
        self.memory = ConversationMemory(max_history=10)

        # Initialize vector store lazily
        self.vector_store = None
        self.vector_manager = None

    def _get_vector_store(self):
        """Lazy initialization of vector store"""
        if self.vector_store is None:
            try:
                from vector_store import VectorStoreManager
                self.vector_manager = VectorStoreManager()
                if self.vector_manager.check_index_exists():
                    self.vector_store = self.vector_manager.get_vector_store()
                else:
                    logger.warning("Vector store not found")
            except Exception as e:
                logger.error(f"Error loading vector store: {e}")
        return self.vector_store

    def initialize(self):
        """Initialize the chatbot"""
        if self._initialized:
            return True

        try:
            logger.info("Initializing Gemini client...")
            api_key = os.getenv("GOOGLE_API_KEY")
            if not api_key:
                raise ValueError("GOOGLE_API_KEY not found in environment variables")

            genai.configure(api_key=api_key)
            self.client = genai.GenerativeModel(self.model_name)

            # Test the connection
            test_response = self.client.generate_content("Say hello")
            logger.info(f"✓ Gemini initialized successfully with model: {self.model_name}")

            self._initialized = True
            logger.info("✓ Smart Legal Chatbot initialized")
            return True

        except Exception as e:
            logger.error(f"Initialization failed: {e}")
            return False

    def query(self, question, use_history=True):
        """Smart query: Try RAG first, if no relevant docs found, use Gemini directly"""
        if not self._initialized:
            success = self.initialize()
            if not success:
                return {
                    "answer": "**❌ System Initialization Failed**\n\nPlease check your Google API key and try again.",
                    "source_documents": []
                }

        try:
            # Rate limiting
            current_time = time.time()
            time_since_last_call = current_time - self.last_call_time
            if time_since_last_call < self.min_call_interval:
                time.sleep(self.min_call_interval - time_since_last_call)

            logger.info(f"Processing question: {question[:100]}...")

            # Try to get vector store
            vector_store = self._get_vector_store()

            if vector_store:
                # STEP 1: Search Pinecone for relevant documents
                logger.info("Searching Pinecone for relevant documents...")
                docs = vector_store.similarity_search(question, k=5)

                if docs:
                    # Check if the specific article/section is mentioned in the documents
                    query_lower = question.lower()
                    is_specific_legal_query = self._is_specific_legal_query(query_lower)

                    if is_specific_legal_query and not self._contains_specific_legal_info(query_lower, docs):
                        logger.info("Specific legal reference not found, using direct Gemini...")
                        response = self._direct_gemini_approach(question, use_history)
                    else:
                        logger.info(f"Using RAG with {len(docs)} documents...")
                        response = self._enhanced_rag_approach(question, docs, use_history)
                else:
                    # No documents found
                    logger.info("No documents found, using direct Gemini...")
                    response = self._direct_gemini_approach(question, use_history)
            else:
                # No vector store available
                logger.info("Vector store not available, using direct Gemini...")
                response = self._direct_gemini_approach(question, use_history)

            # Add to conversation history
            if use_history:
                self.memory.add_to_history(question, response["answer"])

            return response

        except Exception as e:
            logger.error(f"Query failed: {e}")
            response = self._fallback_approach(question)
            if use_history:
                self.memory.add_to_history(question, response["answer"])
            return response

    def _is_specific_legal_query(self, query: str) -> bool:
        """Check if the query is asking for a specific legal article/section"""
        legal_indicators = [
            'article', 'section', 'art.', 'sec.',
            'article 14', 'article 21', 'article 19',
            'section 302', 'section 420', 'section 124a',
            'fundamental right', 'directive principle',
            'indian constitution', 'ipc', 'indian penal code'
        ]

        query_lower = query.lower()
        for indicator in legal_indicators:
            if indicator in query_lower:
                return True

        # Check for patterns like "Article X" or "Section X"
        if re.search(r'article\s+\d+', query_lower) or re.search(r'section\s+\d+', query_lower):
            return True

        return False

    def _contains_specific_legal_info(self, query: str, docs: List) -> bool:
        """Check if documents contain specific legal article/section"""
        query_lower = query.lower()

        # Extract article/section numbers
        article_matches = re.findall(r'article\s+(\d+[a-zA-Z]*)', query_lower)
        section_matches = re.findall(r'section\s+(\d+[a-zA-Z]*)', query_lower)
        specific_refs = article_matches + section_matches

        if not specific_refs:
            # Check for general legal terms
            general_legal_terms = ['constitution', 'ipc', 'fundamental right', 'directive principle']
            for term in general_legal_terms:
                if term in query_lower:
                    return True
            return False

        # Check each document
        for doc in docs:
            content_lower = doc.page_content.lower()
            for ref in specific_refs:
                if re.search(rf'article\s+{ref}\b', content_lower) or \
                        re.search(rf'section\s+{ref}\b', content_lower):
                    return True

        return False

    def _enhanced_rag_approach(self, question, docs, use_history=True):
        """Use enhanced RAG approach"""
        try:
            context = self._prepare_enhanced_context(docs)

            conversation_context = ""
            if use_history:
                conversation_context = self.memory.get_formatted_history_for_prompt()

            prompt = self._create_enhanced_rag_prompt(question, context, conversation_context)

            response = self.client.generate_content(prompt)
            self.last_call_time = time.time()

            answer = response.text

            if self._is_rag_failure_response(answer):
                logger.info("RAG response indicates failure, switching to direct Gemini...")
                return self._direct_gemini_approach(question, use_history)

            formatted_answer = self._format_enhanced_rag_answer(answer, docs)

            return {
                "answer": formatted_answer,
                "source_documents": docs
            }

        except Exception as e:
            logger.error(f"Enhanced RAG approach failed: {e}")
            return self._direct_gemini_approach(question, use_history)

    def _prepare_enhanced_context(self, docs):
        """Prepare enhanced context from documents"""
        context_parts = ["**📚 RELEVANT LEGAL DOCUMENTS:**\n"]

        for i, doc in enumerate(docs):
            page = doc.metadata.get('page', 'N/A')
            content = doc.page_content

            # Clean and summarize
            content = re.sub(r'\s+', ' ', content).strip()
            sentences = re.split(r'[.!?]', content)

            # Take first few sentences
            key_sentences = sentences[:3]

            if key_sentences:
                context_entry = f"**📄 Document {i + 1}** (Page {page}):\n"
                for j, sentence in enumerate(key_sentences):
                    if sentence.strip():
                        context_entry += f"  {j + 1}. {sentence.strip()}.\n"
                context_parts.append(context_entry)

        return "\n\n".join(context_parts)

    def _create_enhanced_rag_prompt(self, question, context, conversation_context=""):
        """Create enhanced prompt for RAG approach"""
        return f"""# ROLE: Expert legal assistant for Indian Constitution and IPC

## CONTEXT FROM LEGAL DATABASE:
{context}

## CONVERSATION HISTORY:
{conversation_context}

## USER QUESTION:
"{question}"

## INSTRUCTIONS:
1. Answer based primarily on the provided legal documents
2. Supplement with general legal knowledge if needed
3. Be comprehensive, clear, and accurate
4. Structure your answer with clear sections
5. Use bold for important terms
6. Cite which parts come from documents vs general knowledge

## ANSWER:"""

    def _create_direct_prompt(self, question, conversation_context=""):
        """Create prompt for direct Gemini approach"""
        return f"""# ROLE: Expert legal assistant for Indian Constitution and IPC

## CONTEXT:
Answering from general legal knowledge (database documents not available for this query).

## CONVERSATION HISTORY:
{conversation_context}

## USER QUESTION:
"{question}"

## INSTRUCTIONS:
1. Provide comprehensive, accurate legal information
2. Mention specific Articles/Sections with exact wording if known
3. Include practical implications and examples
4. Structure your answer clearly
5. Acknowledge this is from general knowledge, not database

## ANSWER:"""

    def _is_rag_failure_response(self, answer: str) -> bool:
        """Check if RAG response indicates failure"""
        failure_indicators = [
            "the provided legal documents do not contain",
            "not found in the provided documents",
            "the documents do not mention",
            "cannot provide information based solely on these documents"
        ]

        answer_lower = answer.lower()
        for indicator in failure_indicators:
            if indicator in answer_lower:
                return True
        return False

    def _direct_gemini_approach(self, question, use_history=True):
        """Use Gemini directly without document context"""
        try:
            conversation_context = ""
            if use_history:
                conversation_context = self.memory.get_formatted_history_for_prompt()

            prompt = self._create_direct_prompt(question, conversation_context)

            response = self.client.generate_content(prompt)
            self.last_call_time = time.time()

            answer = response.text
            formatted_answer = self._format_direct_answer(answer, question)

            return {
                "answer": formatted_answer,
                "source_documents": []
            }

        except Exception as e:
            logger.error(f"Direct Gemini approach failed: {e}")
            return self._fallback_approach(question)

    def _format_enhanced_rag_answer(self, answer, docs):
        """Format enhanced RAG answer"""
        unique_pages = sorted(list(set(doc.metadata.get('page', 'N/A') for doc in docs)))

        formatted_answer = f"{answer}\n\n"
        formatted_answer += "---\n"
        formatted_answer += "**📊 Answer Analysis**\n\n"
        formatted_answer += "| Aspect | Details |\n"
        formatted_answer += "|--------|---------|\n"
        formatted_answer += f"| **Source** | Pinecone Legal Database |\n"
        formatted_answer += f"| **Documents Used** | {len(docs)} relevant documents |\n"
        formatted_answer += f"| **Key Pages** | {', '.join(map(str, unique_pages[:3]))} |\n"
        formatted_answer += "| **Confidence** | High (based on legal texts) |\n"

        return formatted_answer

    def _format_direct_answer(self, answer, question):
        """Format direct Gemini answer"""
        formatted_answer = f"{answer}\n\n"
        formatted_answer += "---\n"
        formatted_answer += "**🔍 Information Source**\n\n"
        formatted_answer += "*Note: This answer is based on general legal knowledge. For official legal advice, consult a qualified professional.*"

        return formatted_answer

    def _fallback_approach(self, question):
        """Ultimate fallback approach"""
        try:
            if self.client:
                prompt = f"As an expert legal assistant, provide a comprehensive answer to this question about Indian law: {question}"
                response = self.client.generate_content(prompt)
                return {
                    "answer": f"**⚖️ Legal Analysis:**\n\n{response.text}\n\n*Note: Based on general legal knowledge*",
                    "source_documents": []
                }
        except:
            pass

        return {
            "answer": f"**⚠️ System Notice**\n\nI couldn't access specific legal documents for this query. Here's general guidance:\n\n**Question:** {question}\n\n**Suggested Resources:**\n1. Consult the Constitution of India text\n2. Review the Indian Penal Code\n3. Check Supreme Court judgments\n\n*Please try rephrasing your question or contact support.*",
            "source_documents": []
        }

    def clear_conversation_history(self):
        """Clear the conversation history"""
        self.memory.clear_history()
        logger.info("Conversation history cleared")

    def get_conversation_history(self):
        """Get current conversation history"""
        return self.memory.get_history()


class ConstitutionChatbot:
    def __init__(self):
        self.chatbot = SmartLegalChatbot()
        self._initialized = False

    def initialize_qa_chain(self):
        """Initialize the chatbot"""
        if self._initialized:
            return True

        success = self.chatbot.initialize()
        self._initialized = success
        return success

    def query(self, question, use_history=True):
        """Query the chatbot"""
        return self.chatbot.query(question, use_history)

    def clear_conversation_history(self):
        """Clear conversation history"""
        self.chatbot.clear_conversation_history()

    def get_conversation_history(self):
        """Get conversation history"""
        return self.chatbot.get_conversation_history()