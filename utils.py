import zipfile
import io
import os
from pathlib import Path
from typing import List, Dict, Any

def create_project_zip(converted_code: Dict[str, Any]) -> bytes:
    """Create a ZIP file containing the converted Flutter project"""
    zip_buffer = io.BytesIO()
    
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        # Add converted files
        if 'files' in converted_code:
            for file_path, content in converted_code['files'].items():
                # Ensure proper path structure
                if not file_path.startswith('lib/') and not file_path.startswith('test/') and file_path.endswith('.dart'):
                    if 'widget' in file_path or 'component' in file_path:
                        file_path = f'lib/widgets/{Path(file_path).name}'
                    elif 'service' in file_path:
                        file_path = f'lib/services/{Path(file_path).name}'
                    else:
                        file_path = f'lib/{Path(file_path).name}'
                
                zip_file.writestr(file_path, content)
        
        # Add documentation
        if 'documentation' in converted_code:
            for doc_name, doc_content in converted_code['documentation'].items():
                if doc_name.endswith('.md'):
                    zip_file.writestr(doc_name, doc_content)
                else:
                    zip_file.writestr(f'docs/{doc_name}.md', str(doc_content))
        
        # Add project metadata
        if 'conversion_summary' in converted_code:
            import json
            summary_json = json.dumps(converted_code['conversion_summary'], indent=2)
            zip_file.writestr('conversion_summary.json', summary_json)
    
    zip_buffer.seek(0)
    return zip_buffer.getvalue()

def validate_angular_files(uploaded_files) -> Dict[str, Any]:
    """Validate uploaded files to ensure they represent an Angular project"""
    validation_result = {
        'is_valid': False,
        'message': '',
        'detected_files': {
            'components': 0,
            'services': 0,
            'modules': 0,
            'templates': 0,
            'styles': 0,
            'config': 0
        }
    }
    
    angular_indicators = [
        '@Component',
        '@Injectable',
        '@NgModule',
        '@Directive',
        '@Pipe',
        'Angular',
        'ng-',
        '*ngFor',
        '*ngIf'
    ]
    
    typescript_files = 0
    angular_patterns_found = 0
    
    for file in uploaded_files:
        try:
            content = file.getvalue().decode('utf-8', errors='ignore')
            filename = getattr(file, 'name', 'unknown').lower()
            
            # Count file types
            if filename.endswith('.ts'):
                typescript_files += 1
                if '@component' in content.lower():
                    validation_result['detected_files']['components'] += 1
                if '@injectable' in content.lower():
                    validation_result['detected_files']['services'] += 1
                if '@ngmodule' in content.lower():
                    validation_result['detected_files']['modules'] += 1
            elif filename.endswith('.html'):
                validation_result['detected_files']['templates'] += 1
            elif filename.endswith(('.css', '.scss')):
                validation_result['detected_files']['styles'] += 1
            elif filename.endswith('.json'):
                validation_result['detected_files']['config'] += 1
            
            # Check for Angular indicators
            for indicator in angular_indicators:
                if indicator.lower() in content.lower():
                    angular_patterns_found += 1
                    break
        
        except Exception:
            continue
    
    # Validation logic
    if typescript_files == 0:
        validation_result['message'] = 'No TypeScript files detected. Please upload Angular project files.'
    elif angular_patterns_found == 0:
        validation_result['message'] = 'No Angular patterns detected in uploaded files.'
    elif validation_result['detected_files']['components'] == 0:
        validation_result['message'] = 'No Angular components detected. Upload component files to proceed.'
    else:
        validation_result['is_valid'] = True
        validation_result['message'] = f"Valid Angular project detected with {validation_result['detected_files']['components']} components"
    
    return validation_result

def format_file_size(size_bytes: int) -> str:
    """Format file size in human readable format"""
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB"]
    i = 0
    size = float(size_bytes)
    
    while size >= 1024.0 and i < len(size_names) - 1:
        size /= 1024.0
        i += 1
    
    return f"{size:.1f} {size_names[i]}"

def extract_angular_dependencies(package_json_content: str) -> List[str]:
    """Extract Angular dependencies from package.json"""
    try:
        import json
        package_data = json.loads(package_json_content)
        dependencies = package_data.get('dependencies', {})
        dev_dependencies = package_data.get('devDependencies', {})
        
        angular_deps = []
        all_deps = {**dependencies, **dev_dependencies}
        
        for dep_name in all_deps.keys():
            if 'angular' in dep_name.lower() or dep_name.startswith('@angular'):
                angular_deps.append(dep_name)
        
        return angular_deps
    except:
        return []

def generate_flutter_dependencies(angular_deps: List[str]) -> Dict[str, str]:
    """Map Angular dependencies to Flutter equivalents"""
    dependency_mapping = {
        '@angular/forms': 'flutter_form_builder: ^9.1.0',
        '@angular/router': 'go_router: ^12.0.0',
        '@angular/common/http': 'http: ^1.1.0',
        '@angular/animations': 'flutter/animation',
        'rxjs': 'stream_transform: ^2.1.0',
        'bootstrap': 'flutter_bootstrap: ^2.0.0',
        'material-design-icons': 'material_design_icons_flutter: ^7.0.0'
    }
    
    flutter_deps = {}
    
    for angular_dep in angular_deps:
        if angular_dep in dependency_mapping:
            flutter_equiv = dependency_mapping[angular_dep]
            if ':' in flutter_equiv:
                name, version = flutter_equiv.split(': ')
                flutter_deps[name] = version
            else:
                flutter_deps[flutter_equiv] = 'latest'
    
    # Add common Flutter dependencies
    flutter_deps.update({
        'flutter': 'sdk: flutter',
        'provider': '^6.0.5',
        'shared_preferences': '^2.2.0',
        'http': '^1.1.0'
    })
    
    return flutter_deps

def sanitize_filename(filename: str) -> str:
    """Sanitize filename for cross-platform compatibility"""
    # Remove or replace invalid characters
    invalid_chars = '<>:"/\\|?*'
    sanitized = filename
    
    for char in invalid_chars:
        sanitized = sanitized.replace(char, '_')
    
    # Remove multiple consecutive underscores
    while '__' in sanitized:
        sanitized = sanitized.replace('__', '_')
    
    # Remove leading/trailing underscores and dots
    sanitized = sanitized.strip('_.')
    
    return sanitized

def create_directory_structure(files: Dict[str, str]) -> Dict[str, List[str]]:
    """Analyze converted files and create directory structure"""
    structure = {
        'lib': [],
        'lib/widgets': [],
        'lib/services': [],
        'lib/models': [],
        'lib/utils': [],
        'lib/screens': [],
        'test': [],
        'docs': []
    }
    
    for file_path in files.keys():
        # Determine which directory the file belongs to
        if file_path.startswith('lib/'):
            parts = file_path.split('/')
            if len(parts) > 2:
                directory = '/'.join(parts[:-1])
                if directory not in structure:
                    structure[directory] = []
                structure[directory].append(parts[-1])
            else:
                structure['lib'].append(parts[-1])
        elif file_path.startswith('test/'):
            structure['test'].append(Path(file_path).name)
        elif file_path.endswith('.md'):
            structure['docs'].append(Path(file_path).name)
    
    return structure
