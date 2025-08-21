import streamlit as st
import os
import zipfile
import tempfile
import json
from pathlib import Path
import shutil
from converter import AngularToFlutterConverter
from utils import create_project_zip, validate_angular_files, format_file_size

# Configure page
st.set_page_config(
    page_title="Angular to Flutter Converter",
    page_icon="🔄",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for professional styling
st.markdown("""
<style>
    .main-header {
        text-align: center;
        padding: 2rem 0;
        border-bottom: 1px solid #e1e4e8;
        margin-bottom: 2rem;
    }
    .feature-card {
        background: white;
        padding: 1.5rem;
        border-radius: 8px;
        border: 1px solid #e1e4e8;
        margin: 1rem 0;
    }
    .upload-section {
        border: 2px dashed #0070F3;
        border-radius: 8px;
        padding: 2rem;
        text-align: center;
        margin: 1rem 0;
    }
    .status-success {
        color: #00D924;
        font-weight: bold;
    }
    .status-error {
        color: #ff0000;
        font-weight: bold;
    }
    .status-warning {
        color: #ff9500;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

def initialize_session_state():
    """Initialize session state variables"""
    if 'api_key' not in st.session_state:
        st.session_state.api_key = ""
    if 'api_service' not in st.session_state:
        st.session_state.api_service = "Groq"  # Default to Groq
    if 'uploaded_files' not in st.session_state:
        st.session_state.uploaded_files = []
    if 'conversion_status' not in st.session_state:
        st.session_state.conversion_status = None
    if 'converted_code' not in st.session_state:
        st.session_state.converted_code = None
    if 'project_structure' not in st.session_state:
        st.session_state.project_structure = {}
    if 'llm_stats' not in st.session_state:
        st.session_state.llm_stats = None

def main():
    initialize_session_state()
    
    # Header
    st.markdown("""
    <div class="main-header">
        <h1>🔄 Angular to Flutter Converter</h1>
        <p>Transform your Angular applications to Flutter with AI-powered conversion</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Sidebar for API configuration
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # API Service Selection
        st.subheader("AI Service Configuration")
        api_service = st.selectbox(
            "Choose AI Service",
            ["Anthropic Claude", "Groq", "Groq (Large Files)"],
            index=0,
            help="Select the AI service for code conversion. 'Groq (Large Files)' uses llama-3.1-8b-instant for handling larger codebases."
        )
        
        # Store service choice in session state
        if 'api_service' not in st.session_state:
            st.session_state.api_service = api_service
        if api_service != st.session_state.api_service:
            st.session_state.api_service = api_service
            # Clear API key when switching services
            st.session_state.api_key = ""
        
        # API Key configuration based on selected service
        if api_service == "Anthropic Claude":
            api_key = st.text_input(
                "Anthropic API Key",
                type="password",
                value=st.session_state.api_key,
                help="Enter your Anthropic API key for AI-powered conversion"
            )
            env_var_name = "ANTHROPIC_API_KEY"
        else:  # Groq or Groq (Large Files)
            model_info = ""
            if api_service == "Groq":
                model_info = " (llama-3.3-70b-versatile)"
            elif api_service == "Groq (Large Files)":
                model_info = " (llama-3.1-8b-instant for large codebases)"
            
            api_key = st.text_input(
                f"Groq API Key{model_info}",
                type="password",
                value=st.session_state.api_key,
                help=f"Enter your Groq API key for AI-powered conversion{model_info}. Get your free API key at https://console.groq.com/keys"
            )
            env_var_name = "GROQ_API_KEY"
        
        if api_key != st.session_state.api_key:
            st.session_state.api_key = api_key
        
        # Environment variable fallback
        if not api_key:
            env_key = st.secrets[env_var_name]
            if env_key:
                st.session_state.api_key = env_key
                st.success(f"✅ Using {api_service} API key from environment")
            else:
                st.warning(f"⚠️ No {api_service} API key configured")
                if api_service == "Groq":
                    st.info("💡 Get your free Groq API key at: https://console.groq.com/keys")
                else:
                    st.info("💡 Get your Anthropic API key at: https://console.anthropic.com/")
        else:
            model_display = ""
            if api_service == "Groq":
                model_display = " (llama-3.3-70b-versatile)"
            elif api_service == "Groq (Large Files)":
                model_display = " (llama-3.1-8b-instant)"
            
            st.success(f"✅ {api_service}{model_display} API key configured")
            st.caption("API key will be validated during conversion")
        
        st.divider()
        
        # Conversion settings
        st.subheader("Conversion Options")
        include_docs = st.checkbox("Generate comprehensive documentation", value=True)
        preserve_structure = st.checkbox("Preserve file structure", value=True)
        include_tests = st.checkbox("Generate Flutter tests", value=False)
        
        st.subheader("Batch Processing")
        batch_size = st.slider("Batch Size", min_value=5, max_value=50, value=10, 
                             help="Number of files to process in each batch. Larger batches use more memory but may be faster.")
        max_workers = st.slider("Max Workers", min_value=1, max_value=8, value=4,
                               help="Number of parallel workers for processing batches. More workers = faster processing but higher resource usage.")
        
        if len(st.session_state.uploaded_files) > 100:
            st.info("💡 **Large Project Detected**: Batch processing will automatically filter and optimize for efficiency.")
        
        st.info("💡 **Note**: The converter works even without an API key by generating basic Flutter templates. With a valid API key, you get AI-powered intelligent conversion.")
        
        st.divider()
        
        # Project statistics
        if st.session_state.uploaded_files:
            st.subheader("📊 Project Statistics")
            total_files = len(st.session_state.uploaded_files)
            total_size = sum(len(file.getvalue()) for file in st.session_state.uploaded_files)
            
            st.metric("Total Files", total_files)
            st.metric("Total Size", format_file_size(total_size))
            
        # LLM Call Statistics
        if 'llm_stats' in st.session_state and st.session_state.get('llm_stats'):
            st.divider()
            st.subheader("🤖 LLM Usage Statistics")
            llm_stats = st.session_state.llm_stats
            
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                st.metric("Total Calls", llm_stats.get('total_calls', 0))
            with col_b:
                st.metric("Successful", llm_stats.get('successful_calls', 0))
            with col_c:
                st.metric("Failed", llm_stats.get('failed_calls', 0))
            
            if llm_stats.get('call_details'):
                with st.expander("📋 Call Details"):
                    for call in llm_stats['call_details']:
                        status_emoji = "✅" if call['status'] == 'success' else "❌"
                        st.write(f"{status_emoji} **{call['file']}** - {call['service']} ({call['duration']}s)")
                        if call['status'] == 'failed' and 'error' in call:
                            st.error(f"Error: {call['error']}")
                        st.caption(f"Model: {call.get('model', 'Unknown')} | Time: {call['timestamp']}")
                        st.divider()
    
    # Main content area
    col1, col2 = st.columns([2, 1])
    
    with col1:
        # File Upload Section
        st.header("📁 Upload Angular Project")
        
        # File upload options
        upload_option = st.radio(
            "Upload Method",
            ["Individual Files", "ZIP Archive"],
            horizontal=True,
            help="Choose to upload individual files or a ZIP archive containing your Angular project"
        )
        
        if upload_option == "Individual Files":
            uploaded_files = st.file_uploader(
                "Choose Angular project files",
                type=['ts', 'html', 'css', 'scss', 'json', 'js'],
                accept_multiple_files=True,
                help="Upload your Angular project files (.ts, .html, .css, .scss, .json, .js)"
            )
        else:
            zip_file = st.file_uploader(
                "Choose Angular project ZIP file",
                type=['zip'],
                accept_multiple_files=False,
                help="Upload a ZIP archive containing your Angular project"
            )
            
            uploaded_files = []
            if zip_file:
                # Extract ZIP file
                try:
                    with zipfile.ZipFile(zip_file, 'r') as zip_ref:
                        extracted_files = []
                        for file_info in zip_ref.filelist:
                            # Skip directories and hidden files
                            if not file_info.is_dir() and not file_info.filename.startswith('.'):
                                # Check if file has valid extension
                                if any(file_info.filename.lower().endswith(ext) for ext in ['.ts', '.html', '.css', '.scss', '.json', '.js']):
                                    file_content = zip_ref.read(file_info.filename)
                                    # Create a simple file-like object that mimics Streamlit's uploaded file
                                    class MockUploadedFile:
                                        def __init__(self, name, content):
                                            self.name = name
                                            self._content = content
                                        
                                        def getvalue(self):
                                            return self._content
                                        
                                        def read(self):
                                            return self._content
                                    
                                    file_obj = MockUploadedFile(file_info.filename, file_content)
                                    extracted_files.append(file_obj)
                        
                        uploaded_files = extracted_files
                        if extracted_files:
                            st.success(f"✅ Successfully extracted {len(extracted_files)} files from ZIP archive")
                        else:
                            st.warning("⚠️ No valid Angular files found in ZIP archive")
                            
                except zipfile.BadZipFile:
                    st.error("❌ Invalid ZIP file. Please upload a valid ZIP archive.")
                except Exception as e:
                    st.error(f"❌ Error extracting ZIP file: {str(e)}")
        
        if uploaded_files:
            st.session_state.uploaded_files = uploaded_files
            
            # Display uploaded files
            st.subheader("📋 Uploaded Files")
            
            # Validate files
            validation_result = validate_angular_files(uploaded_files)
            
            if validation_result['is_valid']:
                st.success(f"✅ Valid Angular project detected with {len(uploaded_files)} files")
            else:
                st.warning("⚠️ " + validation_result['message'])
            
            # File list
            for i, file in enumerate(uploaded_files):
                # Handle both regular uploaded files and extracted files
                file_name = getattr(file, 'name', f'file_{i}')
                file_size = len(file.getvalue()) if hasattr(file, 'getvalue') else 0
                
                with st.expander(f"{file_name} ({format_file_size(file_size)})"):
                    try:
                        file_content = file.getvalue().decode('utf-8', errors='ignore')
                        st.code(file_content[:500] + "..." if len(file_content) > 500 else file_content)
                    except Exception as e:
                        st.error(f"Error reading file content: {str(e)}")
        
        # Conversion Section
        if st.session_state.uploaded_files:
            st.header("🔄 Convert to Flutter")
            
            # Conversion options
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                include_docs = st.checkbox("Include Documentation", value=True)
            with col_b:
                preserve_structure = st.checkbox("Preserve File Structure", value=True)
            with col_c:
                include_tests = st.checkbox("Generate Tests", value=False)
            
            if not st.session_state.api_key:
                api_service = st.session_state.get('api_service', 'AI service')
                st.warning(f"⚠️ No {api_service} API key configured. Conversion will use basic templates.")
            
            if st.button("🚀 Start Conversion", type="primary", use_container_width=True):
                with st.spinner("Converting your Angular project to Flutter..."):
                    try:
                        convert_project(include_docs, preserve_structure, include_tests, batch_size, max_workers)
                    except Exception as e:
                        st.error(f"Error during conversion: {str(e)}")
                        import traceback
                        st.code(traceback.format_exc())
        
        elif not st.session_state.uploaded_files:
            st.info("📁 Please upload Angular project files to begin conversion")
    
    with col2:
        # Progress and Status
        st.header("📈 Conversion Status")
        
        if st.session_state.conversion_status:
            status = st.session_state.conversion_status
            
            if status['stage'] == 'completed':
                st.success("✅ Conversion completed successfully!")
                
                # Download section
                if st.session_state.converted_code:
                    st.header("⬇️ Download Results")
                    
                    # Create download button
                    zip_data = create_project_zip(st.session_state.converted_code)
                    
                    st.download_button(
                        label="📦 Download Flutter Project",
                        data=zip_data,
                        file_name="converted_flutter_project.zip",
                        mime="application/zip",
                        use_container_width=True
                    )
                    
                    # Show conversion summary
                    st.subheader("📊 Conversion Summary")
                    converted_files = st.session_state.converted_code.get('files', {})
                    st.metric("Converted Files", len(converted_files))
                    
                    if 'documentation' in st.session_state.converted_code:
                        st.metric("Documentation Pages", len(st.session_state.converted_code['documentation']))
                    
                    # Show batch processing stats
                    if 'batch_stats' in st.session_state.converted_code:
                        batch_stats = st.session_state.converted_code['batch_stats']
                        st.subheader("⚡ Batch Processing Stats")
                        
                        col_x, col_y, col_z = st.columns(3)
                        with col_x:
                            st.metric("Total Files", batch_stats.get('total_files_uploaded', 0))
                            st.metric("Filtered Files", batch_stats.get('filtered_files', 0))
                        with col_y:
                            st.metric("Convertible", batch_stats.get('convertible_files', 0))
                            st.metric("Skipped Files", batch_stats.get('skipped_files', 0))
                        with col_z:
                            st.metric("Batch Size", batch_stats.get('batch_size', 0))
                            st.metric("Workers Used", batch_stats.get('max_workers', 0))
                    
                    # Show LLM usage summary
                    if 'llm_stats' in st.session_state.converted_code:
                        llm_stats = st.session_state.converted_code['llm_stats']
                        st.subheader("🤖 API Usage Summary")
                        
                        col_x, col_y = st.columns(2)
                        with col_x:
                            st.metric("Total API Calls", llm_stats.get('total_calls', 0))
                            st.metric("Successful Calls", llm_stats.get('successful_calls', 0))
                        with col_y:
                            st.metric("Failed Calls", llm_stats.get('failed_calls', 0))
                            st.metric("Service Used", llm_stats.get('api_service', 'N/A'))
            
            elif status['stage'] == 'error':
                st.error(f"❌ Conversion failed: {status.get('message', 'Unknown error')}")
            
            elif status['stage'] == 'processing':
                st.info(f"⏳ {status.get('message', 'Processing...')}")
                
                # Progress bar
                if 'progress' in status:
                    st.progress(status['progress'])
        
        else:
            st.info("🎯 Ready to convert your Angular project to Flutter")
            
            # Feature highlights
            st.markdown("""
            ### ✨ Features
            - 🤖 AI-powered code conversion
            - 📚 Comprehensive documentation
            - 🏗️ Structure preservation
            - 🧪 Test generation
            - 📦 Ready-to-use Flutter project
            """)

def convert_project(include_docs, preserve_structure, include_tests, batch_size=10, max_workers=4):
    """Convert Angular project to Flutter"""
    try:
        # Check if we have files to convert
        if not st.session_state.uploaded_files:
            st.error("No files uploaded for conversion")
            return
        
        # Update status
        st.session_state.conversion_status = {
            'stage': 'processing',
            'message': 'Initializing conversion...',
            'progress': 0.1
        }
        
        # Initialize converter with selected service and batch processing
        api_key_to_use = st.session_state.api_key if st.session_state.api_key else ""
        print(f"[APP] Initializing converter with API key: {'***' if api_key_to_use else 'None'}, Service: {st.session_state.api_service}")
        
        try:
            converter = AngularToFlutterConverter(
                api_key=api_key_to_use,
                api_service=st.session_state.api_service,
                include_docs=include_docs,
                preserve_structure=preserve_structure,
                include_tests=include_tests,
                batch_size=batch_size,
                max_workers=max_workers
            )
        except Exception as init_error:
            st.error(f"Failed to initialize converter: {str(init_error)}")
            st.session_state.conversion_status = {
                'stage': 'error',
                'message': f'Initialization failed: {str(init_error)}'
            }
            return
        
        # Update status
        st.session_state.conversion_status = {
            'stage': 'processing',
            'message': 'Converting Angular files to Flutter...',
            'progress': 0.5
        }
        
        # Convert files
        try:
            result = converter.convert_project(st.session_state.uploaded_files)
        except Exception as conversion_error:
            st.error(f"Conversion failed: {str(conversion_error)}")
            st.session_state.conversion_status = {
                'stage': 'error',
                'message': f'Conversion failed: {str(conversion_error)}'
            }
            return
        
        # Store results
        st.session_state.converted_code = result
        
        # Store LLM statistics
        if 'llm_stats' in result:
            st.session_state.llm_stats = result['llm_stats']
            
            # Show immediate feedback about API issues
            llm_stats = result['llm_stats']
            if llm_stats.get('failed_calls', 0) > 0:
                st.warning(f"⚠️ {llm_stats['failed_calls']} API calls failed. Check your {llm_stats['api_service']} API key configuration.")
        
        # Final status
        st.session_state.conversion_status = {
            'stage': 'completed',
            'message': 'Conversion completed successfully!',
            'progress': 1.0
        }
        
        st.success("✅ Conversion completed! Check the download section on the right.")
        
    except Exception as e:
        st.error(f"Unexpected error during conversion: {str(e)}")
        st.session_state.conversion_status = {
            'stage': 'error',
            'message': str(e)
        }

if __name__ == "__main__":
    main()
