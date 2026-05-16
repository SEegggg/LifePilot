import json
import os
import pathlib
from typing import Any, Dict, List, Optional
import base64
from PIL import Image
import fitz  # PyMuPDF for PDF processing
import io

from pilot.toolkits.base import BaseToolkit
from pilot.toolkits.function_tool import FunctionTool
from ocr_toolkit import OCRToolkit

class InformationExtractorToolkit(BaseToolkit):
    r"""信息提取工具包，用于从information文件夹中提取各种信息来填写问卷"""

    def __init__(self, information_dir: str = "./information"):
        r"""Initialize the information extractor toolkit.
        
        Args:
            information_dir (str): Path to the information directory.
        """
        self.information_dir = pathlib.Path(information_dir)
        self._loaded_data = {}
        
        # 初始化OCR工具包
        self.ocr_toolkit = OCRToolkit()
        
        self._load_all_files()

    def _load_all_files(self):
        """加载所有信息文件到内存中（支持多级目录）"""
        if not self.information_dir.exists():
            print(f"Warning: Information directory {self.information_dir} does not exist")
            return
        
        # 递归遍历所有子目录
        for file_path in self.information_dir.rglob("*"):
            if file_path.is_file():
                try:
                    # 使用相对路径作为键，保持目录结构信息
                    relative_path = file_path.relative_to(self.information_dir)
                    file_key = str(relative_path)
                    
                    if file_path.suffix.lower() == '.json':
                        with open(file_path, 'r', encoding='utf-8') as f:
                            self._loaded_data[file_key] = json.load(f)
                    elif file_path.suffix.lower() in ['.txt', '.md']:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            self._loaded_data[file_key] = f.read()
                    elif file_path.suffix.lower() in ['.png', '.jpg', '.jpeg', '.bmp', '.tiff']:
                        # 对于图片文件，存储文件路径和目录信息
                        self._loaded_data[file_key] = {
                            'type': 'image',
                            'path': str(file_path),
                            'directory': str(relative_path.parent) if relative_path.parent != pathlib.Path('.') else 'root',
                            'content': None  # 延迟加载
                        }
                    elif file_path.suffix.lower() == '.pdf':
                        # 对于PDF文件，存储文件路径和目录信息
                        self._loaded_data[file_key] = {
                            'type': 'pdf',
                            'path': str(file_path),
                            'directory': str(relative_path.parent) if relative_path.parent != pathlib.Path('.') else 'root',
                            'content': None  # 延迟加载
                        }
                    print(f"Loaded {file_key} from directory: {relative_path.parent}")
                except Exception as e:
                    print(f"Failed to load {file_path.name}: {e}")

    def extract_personal_info(self, field_name: str) -> str:
        r"""从个人信息文件中提取指定字段的信息。
        
        Args:
            field_name (str): 需要提取的字段名称，例如：姓名、性别、年龄、手机号、邮箱、所在城市等
            
        Returns:
            str: 提取到的信息，如果找不到则返回空字符串
        """
        # 首先尝试从JSON文件中提取
        for filename, data in self._loaded_data.items():
            if isinstance(data, dict):
                # 递归搜索字典中的值
                result = self._search_in_dict(data, field_name)
                if result:
                    return str(result)
        
        # 如果JSON中找不到，尝试从文本文件中提取
        for filename, data in self._loaded_data.items():
            if isinstance(data, str):
                result = self._extract_from_text(data, field_name)
                if result:
                    return result
        
        return ""

    def extract_contact_info(self, info_type: str) -> str:
        r"""提取联系信息。
        
        Args:
            info_type (str): 联系信息类型，如：手机号、邮箱、地址、公司名称、职位等
            
        Returns:
            str: 提取到的联系信息
        """
        return self.extract_personal_info(info_type)

    def extract_professional_info(self, info_type: str) -> str:
        r"""提取职业相关信息。
        
        Args:
            info_type (str): 职业信息类型，如：职业、工作年限、专业、学历、技能等
            
        Returns:
            str: 提取到的职业信息
        """
        return self.extract_personal_info(info_type)

    def get_resume_content(self) -> str:
        r"""获取完整的简历内容。
        
        Returns:
            str: 简历的完整文本内容
        """
        for filename, data in self._loaded_data.items():
            if 'resume' in filename.lower() or '简历' in filename.lower():
                return str(data)
        return ""

    def get_personal_statement(self) -> str:
        r"""获取个人陈述内容。
        
        Returns:
            str: 个人陈述的完整文本内容
        """
        for filename, data in self._loaded_data.items():
            if 'statement' in filename.lower() or '陈述' in filename.lower():
                return str(data)
        return ""

    def extract_image_content(self, image_name: str = "") -> str:
        r"""提取图片文件中的文字内容（OCR识别）。
        
        Args:
            image_name (str): 图片文件名。如果为空，则处理所有图片文件
            
        Returns:
            str: 提取的文字内容
        """
        results = []
        
        for filename, data in self._loaded_data.items():
            # 如果指定了图片名称，只处理指定的图片
            if image_name and image_name.lower() not in filename.lower():
                continue
                
            if isinstance(data, dict) and data.get('type') == 'image':
                try:
                    image_path = data['path']
                    
                    # 使用OCR工具包进行文字识别
                    ocr_text = self.ocr_toolkit.extract_text_from_image(image_path)
                    
                    if ocr_text:
                        # 存储OCR结果到数据中
                        data['ocr_content'] = ocr_text
                        results.append(f"图片文件: {filename}\n文字内容:\n{ocr_text}")
                    else:
                        results.append(f"图片文件: {filename}\n无法识别文字内容")
                        
                except Exception as e:
                    results.append(f"处理图片 {filename} 时出错: {e}")
        
        return '\n\n'.join(results) if results else "未找到图片文件或无法识别文字内容"

    def extract_pdf_content(self, pdf_name: str = "") -> str:
        r"""提取PDF文档的文字内容。
        
        Args:
            pdf_name (str): PDF文件名。如果为空，则处理所有PDF文件
            
        Returns:
            str: 提取的文字内容
        """
        results = []
        
        for filename, data in self._loaded_data.items():
            # 如果指定了PDF名称，只处理指定的PDF
            if pdf_name and pdf_name.lower() not in filename.lower():
                continue
                
            if isinstance(data, dict) and data.get('type') == 'pdf':
                try:
                    pdf_path = data['path']
                    
                    # 如果内容还未加载，则加载PDF内容
                    if data['content'] is None:
                        text_content = self._extract_pdf_text_enhanced(pdf_path)
                        data['content'] = text_content
                    
                    results.append(f"PDF文件: {filename}\n内容:\n{data['content']}")
                    
                except Exception as e:
                    results.append(f"处理PDF {filename} 时出错: {e}")
        
        return '\n\n'.join(results) if results else "未找到PDF文件"

    def _extract_pdf_text_enhanced(self, pdf_path: str) -> str:
        """增强的PDF文本提取，支持OCR识别"""
        try:
            doc = fitz.open(pdf_path)
            full_text = ""
            
            for page_num in range(doc.page_count):
                page = doc[page_num]
                
                # 首先尝试直接提取文本
                direct_text = page.get_text().strip()
                
                # 如果直接提取的文本很少，可能是扫描版PDF，需要OCR
                if len(direct_text) < 50:
                    print(f"第{page_num + 1}页文本较少，尝试OCR识别...")
                    
                    # 将页面转换为图片
                    mat = fitz.Matrix(2, 2)  # 提高分辨率
                    pix = page.get_pixmap(matrix=mat)
                    img_data = pix.tobytes("png")
                    
                    # 使用OCR工具包识别
                    ocr_text = self.ocr_toolkit.extract_text_from_pdf_page(img_data)
                    if ocr_text:
                        page_text = ocr_text
                    else:
                        page_text = direct_text
                else:
                    page_text = direct_text
                
                full_text += f"\n--- 第{page_num + 1}页 ---\n{page_text}\n"
            
            doc.close()
            return full_text.strip()
            
        except Exception as e:
            return f"PDF处理错误: {e}"

    def get_image_file_path(self, image_name: str) -> str:
        r"""获取指定图片文件的完整路径，用于文件上传。
        
        Args:
            image_name (str): 图片文件名或包含的关键词
            
        Returns:
            str: 图片文件的完整路径
        """
        for filename, data in self._loaded_data.items():
            if isinstance(data, dict) and data.get('type') == 'image':
                if image_name.lower() in filename.lower():
                    return data['path']
        return ""

    def get_pdf_file_path(self, pdf_name: str) -> str:
        r"""获取指定PDF文件的完整路径，用于文件上传。
        
        Args:
            pdf_name (str): PDF文件名或包含的关键词
            
        Returns:
            str: PDF文件的完整路径
        """
        for filename, data in self._loaded_data.items():
            if isinstance(data, dict) and data.get('type') == 'pdf':
                if pdf_name.lower() in filename.lower():
                    return data['path']
        return ""

    def list_image_files(self) -> List[str]:
        r"""列出所有可用的图片文件。
        
        Returns:
            List[str]: 图片文件名列表
        """
        image_files = []
        for filename, data in self._loaded_data.items():
            if isinstance(data, dict) and data.get('type') == 'image':
                image_files.append(filename)
        return image_files

    def list_pdf_files(self) -> List[str]:
        r"""列出所有可用的PDF文件。
        
        Returns:
            List[str]: PDF文件名列表
        """
        pdf_files = []
        for filename, data in self._loaded_data.items():
            if isinstance(data, dict) and data.get('type') == 'pdf':
                pdf_files.append(filename)
        return pdf_files

    def search_information(self, keyword: str) -> str:
        r"""在所有信息文件中搜索包含指定关键词的内容。
        
        Args:
            keyword (str): 要搜索的关键词
            
        Returns:
            str: 包含关键词的相关信息
        """
        results = []
        keyword_lower = keyword.lower()
        
        for filename, data in self._loaded_data.items():
            if isinstance(data, dict):
                # 搜索字典中的值
                dict_results = self._search_keyword_in_dict(data, keyword_lower)
                if dict_results:
                    results.extend(dict_results)
            elif isinstance(data, str):
                # 搜索文本内容
                lines = data.split('\n')
                for line in lines:
                    if keyword_lower in line.lower():
                        results.append(line.strip())
        
        return '\n'.join(results) if results else ""

    def extract_reimbursement_info(self, field_name: str) -> str:
        r"""从报销情况文件中提取指定字段的信息。
        
        Args:
            field_name (str): 需要提取的字段名称，例如：报销人、报销摘要、报销金额、报销日期等
            
        Returns:
            str: 提取到的报销信息，如果找不到则返回空字符串
        """
        # 首先尝试从PDF文件中提取报销信息
        for filename, data in self._loaded_data.items():
            if isinstance(data, dict) and data.get('type') == 'pdf':
                if '报销' in filename.lower() or 'reimbursement' in filename.lower():
                    try:
                        pdf_path = data['path']
                        # 如果内容还未加载，则加载PDF内容
                        if data['content'] is None:
                            text_content = self._extract_pdf_text(pdf_path)
                            data['content'] = text_content
                        
                        # 从PDF内容中提取指定字段
                        result = self._extract_reimbursement_field(data['content'], field_name)
                        if result:
                            return result
                    except Exception as e:
                        print(f"处理PDF {filename} 时出错: {e}")
        
        # 如果PDF中找不到，尝试从其他文件中提取
        return self.extract_personal_info(field_name)

    def _extract_reimbursement_field(self, content: str, field_name: str) -> str:
        """从报销文件内容中提取指定字段"""
        lines = content.split('\n')
        field_name_lower = field_name.lower()
        
        # 报销相关字段的匹配模式
        patterns = [
            f"{field_name}：",
            f"{field_name}:",
            f"{field_name_lower}：",
            f"{field_name_lower}:",
        ]
        
        for line in lines:
            line = line.strip()
            for pattern in patterns:
                if pattern in line.lower():
                    # 提取冒号后的内容
                    parts = line.split('：') if '：' in line else line.split(':')
                    if len(parts) > 1:
                        value = parts[1].strip()
                        # 清理常见的后缀（如"元"、"年"等）
                        if field_name in ['报销金额', '金额'] and value.endswith('元'):
                            value = value[:-1]
                        elif field_name in ['报销日期', '日期'] and '年' in value:
                            # 转换日期格式：2025年7月23日 -> 2025/7/23
                            import re
                            date_match = re.match(r'(\d{4})年(\d{1,2})月(\d{1,2})日', value)
                            if date_match:
                                year, month, day = date_match.groups()
                                value = f"{year}/{month}/{day}"
                        return value
        
        return ""

    def get_all_reimbursement_info(self) -> dict:
        r"""获取所有报销相关信息。
        
        Returns:
            dict: 包含所有报销信息的字典
        """
        reimbursement_fields = {
            '报销人': self.extract_reimbursement_info('报销人'),
            '报销摘要': self.extract_reimbursement_info('报销摘要'),
            '报销金额': self.extract_reimbursement_info('报销金额'),
            '报销日期': self.extract_reimbursement_info('报销日期'),
        }
        return reimbursement_fields

    def get_enhanced_file_upload_instructions(self, file_type: str) -> str:
        r"""获取增强的文件上传指导说明，用于解决上传失败问题。
        
        Args:
            file_type (str): 文件类型，如：发票、报销、image、pdf等
            
        Returns:
            str: 详细的文件上传操作指导
        """
        file_path = ""
        if "发票" in file_type or "invoice" in file_type.lower():
            file_path = self.get_image_file_path("发票")
        elif "报销" in file_type or "reimbursement" in file_type.lower() or "pdf" in file_type.lower():
            file_path = self.get_pdf_file_path("报销")
        
        if not file_path:
            return f"未找到对应的{file_type}文件"
        
        file_name = file_path.split('\\')[-1] if '\\' in file_path else file_path.split('/')[-1]
        base_dir = "E:\\SCI_research\\cpilot\\information\\"
        
        instructions = f"""
文件上传增强指导 - {file_type}文件:

目标文件路径: {file_path}

多层次点击策略:
1. 首先尝试直接点击文件上传按钮
2. 如果失败，尝试点击按钮的父容器元素
3. 如果仍失败，尝试右键点击后再左键点击
4. 最后尝试使用JavaScript触发点击事件

文件选择操作序列:
1. 当文件选择对话框打开时，在地址栏输入: {base_dir}
2. 按Enter键导航到该目录
3. 查找并点击目标文件: {file_name}
4. 点击"打开"或"Open"按钮确认选择
5. 等待文件上传完成，查看上传进度指示器
6. 验证文件名显示在表单中

故障排除:
- 如果对话框未打开，检查是否有弹窗被阻止
- 如果文件未找到，手动浏览到 {base_dir} 目录
- 如果上传失败，尝试刷新页面后重试
- 确保文件大小不超过网站限制
        """
        
        return instructions.strip()

    def verify_file_exists(self, file_type: str) -> bool:
        r"""验证指定类型的文件是否存在。
        
        Args:
            file_type (str): 文件类型
            
        Returns:
            bool: 文件是否存在
        """
        if "发票" in file_type or "invoice" in file_type.lower():
            file_path = self.get_image_file_path("发票")
        elif "报销" in file_type or "reimbursement" in file_type.lower():
            file_path = self.get_pdf_file_path("报销")
        else:
            return False
        return bool(file_path and pathlib.Path(file_path).exists())

    def list_available_files(self) -> List[str]:
        r"""列出所有可用的信息文件。
        
        Returns:
            List[str]: 可用文件的列表
        """
        return list(self._loaded_data.keys())

    def find_files_by_keywords(self, keywords: List[str], search_content: bool = True) -> Dict[str, Any]:
        r"""根据关键词智能查找相关文件。
        
        Args:
            keywords (List[str]): 关键词列表
            search_content (bool): 是否搜索文件内容，默认True
            
        Returns:
            Dict[str, Any]: 匹配的文件信息，包含匹配度评分
        """
        matches = {}
        
        for file_key, data in self._loaded_data.items():
            match_score = 0
            match_details = []
            
            # 1. 检查文件名匹配
            filename_lower = file_key.lower()
            for keyword in keywords:
                if keyword.lower() in filename_lower:
                    match_score += 10  # 文件名匹配权重更高
                    match_details.append(f"文件名匹配: {keyword}")
            
            # 2. 检查目录路径匹配
            if isinstance(data, dict) and 'directory' in data:
                directory_lower = data['directory'].lower()
                for keyword in keywords:
                    if keyword.lower() in directory_lower:
                        match_score += 5  # 目录匹配权重中等
                        match_details.append(f"目录匹配: {keyword}")
            
            # 3. 搜索文件内容
            if search_content:
                content_to_search = ""
                
                if isinstance(data, str):
                    # 文本文件直接搜索
                    content_to_search = data.lower()
                elif isinstance(data, dict):
                    if data.get('type') == 'image' and 'ocr_content' in data:
                        # 图片OCR内容
                        content_to_search = data['ocr_content'].lower()
                    elif data.get('type') == 'pdf' and data.get('content'):
                        # PDF内容
                        content_to_search = data['content'].lower()
                    elif data.get('type') not in ['image', 'pdf']:
                        # JSON等结构化数据转换为文本搜索
                        content_to_search = str(data).lower()
                
                # 关键词内容匹配
                for keyword in keywords:
                    keyword_lower = keyword.lower()
                    if keyword_lower in content_to_search:
                        # 计算匹配频率
                        frequency = content_to_search.count(keyword_lower)
                        match_score += frequency * 2  # 内容匹配权重
                        match_details.append(f"内容匹配: {keyword} (出现{frequency}次)")
            
            # 如果有匹配，记录结果
            if match_score > 0:
                matches[file_key] = {
                    'score': match_score,
                    'details': match_details,
                    'file_info': data,
                    'type': self._get_file_type(data)
                }
        
        # 按评分排序
        sorted_matches = dict(sorted(matches.items(), key=lambda x: x[1]['score'], reverse=True))
        return sorted_matches

    def smart_extract_info(self, question_text: str, question_type: str = "auto") -> Dict[str, Any]:
        r"""基于问题文本智能提取相关信息。
        
        Args:
            question_text (str): 问题文本
            question_type (str): 问题类型，可选："auto", "personal", "reimbursement", "upload"
            
        Returns:
            Dict[str, Any]: 提取的信息和相关文件
        """
        # 提取关键词
        keywords = self._extract_keywords_from_question(question_text)
        
        # 查找相关文件
        related_files = self.find_files_by_keywords(keywords)
        
        # 根据问题类型和关键词提取信息
        extracted_info = {
            'question': question_text,
            'keywords': keywords,
            'related_files': related_files,
            'extracted_values': {},
            'recommended_files': []
        }
        
        # 自动推断问题类型
        if question_type == "auto":
            question_type = self._infer_question_type(question_text, keywords)
        
        extracted_info['inferred_type'] = question_type
        
        # 根据类型提取信息
        if question_type == "personal":
            for keyword in keywords:
                value = self.extract_personal_info(keyword)
                if value:
                    extracted_info['extracted_values'][keyword] = value
        
        elif question_type == "reimbursement":
            for keyword in keywords:
                value = self.extract_reimbursement_info(keyword)
                if value:
                    extracted_info['extracted_values'][keyword] = value
        
        elif question_type == "upload":
            # 推荐文件上传
            for file_key, match_info in list(related_files.items())[:3]:  # 前3个最相关的文件
                if match_info['type'] in ['image', 'pdf']:
                    file_path = self._get_file_path(file_key)
                    extracted_info['recommended_files'].append({
                        'file': file_key,
                        'path': file_path,
                        'type': match_info['type'],
                        'score': match_info['score']
                    })
        
        # 通用关键词搜索
        for keyword in keywords:
            search_result = self.search_information(keyword)
            if search_result:
                extracted_info['extracted_values'][f'{keyword}_search'] = search_result[:200] + "..." if len(search_result) > 200 else search_result
        
        return extracted_info

    def _extract_keywords_from_question(self, question_text: str) -> List[str]:
        """从问题文本中提取关键词"""
        keywords = []
        
        # 常见问卷关键词映射
        keyword_patterns = {
            # 个人信息
            '姓名': ['姓名', '名字', 'name', '全名'],
            '性别': ['性别', 'gender', '男女'],
            '年龄': ['年龄', 'age', '岁数', '出生'],
            '电话': ['电话', '手机', 'phone', '联系方式', '号码'],
            '邮箱': ['邮箱', 'email', '邮件', '@'],
            '地址': ['地址', '住址', 'address', '所在地', '城市'],
            '职业': ['职业', '工作', 'job', '职位', '公司'],
            '学历': ['学历', '教育', '毕业', '学校', '专业'],
            
            # 报销相关
            '报销': ['报销', 'reimbursement', '费用', '花费'],
            '发票': ['发票', 'invoice', '票据', '凭证'],
            '金额': ['金额', '费用', '价格', '钱', '元', '价值'],
            '日期': ['日期', '时间', 'date', '年', '月', '日'],
            
            # 文件上传
            '上传': ['上传', 'upload', '文件', '附件', '提交'],
            '证明': ['证明', '证书', '材料', '文档'],
            '照片': ['照片', '图片', 'image', 'photo', '截图'],
        }
        
        question_lower = question_text.lower()
        
        # 匹配关键词模式
        for base_keyword, patterns in keyword_patterns.items():
            for pattern in patterns:
                if pattern.lower() in question_lower:
                    keywords.append(base_keyword)
                    break
        
        # 提取明显的关键词（中文词汇）
        import re
        chinese_words = re.findall(r'[\u4e00-\u9fff]+', question_text)
        for word in chinese_words:
            if len(word) >= 2 and word not in keywords:
                keywords.append(word)
        
        return keywords

    def _infer_question_type(self, question_text: str, keywords: List[str]) -> str:
        """推断问题类型"""
        text_lower = question_text.lower()
        
        # 文件上传类型判断
        upload_indicators = ['上传', 'upload', '附件', '文件', '提交', '选择文件']
        if any(indicator in text_lower for indicator in upload_indicators):
            return "upload"
        
        # 报销类型判断
        reimbursement_indicators = ['报销', '费用', '发票', '金额', '票据']
        if any(indicator in keywords for indicator in reimbursement_indicators):
            return "reimbursement"
        
        # 个人信息类型判断
        personal_indicators = ['姓名', '性别', '年龄', '电话', '邮箱', '地址', '职业']
        if any(indicator in keywords for indicator in personal_indicators):
            return "personal"
        
        return "general"

    def _get_file_type(self, data: Any) -> str:
        """获取文件类型"""
        if isinstance(data, dict) and 'type' in data:
            return data['type']
        elif isinstance(data, str):
            return 'text'
        else:
            return 'structured'

    def _get_file_path(self, file_key: str) -> str:
        """获取文件的完整路径"""
        data = self._loaded_data.get(file_key)
        if isinstance(data, dict) and 'path' in data:
            return data['path']
        return str(self.information_dir / file_key)

    def get_ocr_status(self) -> Dict[str, Any]:
        r"""获取OCR引擎状态信息。
        
        Returns:
            Dict[str, Any]: OCR引擎状态和建议
        """
        return self.ocr_toolkit.get_ocr_status()

    def clear_ocr_cache(self):
        r"""清除OCR缓存。"""
        self.ocr_toolkit.clear_cache()

    def get_installation_guide(self) -> str:
        r"""获取OCR库安装指南。
        
        Returns:
            str: 安装指南
        """
        return self.ocr_toolkit.get_installation_guide()

    def _search_in_dict(self, data: Dict, field_name: str) -> Any:
        """在字典中递归搜索指定字段"""
        field_name_lower = field_name.lower()
        
        for key, value in data.items():
            if field_name_lower in key.lower():
                return value
            elif isinstance(value, dict):
                result = self._search_in_dict(value, field_name)
                if result:
                    return result
        return None

    def _search_keyword_in_dict(self, data: Dict, keyword: str) -> List[str]:
        """在字典中搜索包含关键词的值"""
        results = []
        for key, value in data.items():
            if isinstance(value, str) and keyword in value.lower():
                results.append(f"{key}: {value}")
            elif isinstance(value, dict):
                results.extend(self._search_keyword_in_dict(value, keyword))
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, str) and keyword in item.lower():
                        results.append(f"{key}: {item}")
        return results

    def _extract_from_text(self, text: str, field_name: str) -> str:
        """从文本中提取指定字段的信息"""
        lines = text.split('\n')
        field_name_lower = field_name.lower()
        
        # 常见的字段匹配模式
        patterns = [
            f"{field_name}：",
            f"{field_name}:",
            f"{field_name_lower}：",
            f"{field_name_lower}:",
        ]
        
        for line in lines:
            line = line.strip()
            for pattern in patterns:
                if pattern in line.lower():
                    # 提取冒号后的内容
                    parts = line.split('：') if '：' in line else line.split(':')
                    if len(parts) > 1:
                        return parts[1].strip()
        
        return ""

    def _extract_pdf_text(self, pdf_path: str) -> str:
        """从PDF文件中提取文本内容"""
        try:
            doc = fitz.open(pdf_path)
            text_content = ""
            
            for page_num in range(doc.page_count):
                page = doc[page_num]
                text_content += f"\n--- 第{page_num + 1}页 ---\n"
                text_content += page.get_text()
            
            doc.close()
            return text_content.strip()
            
        except Exception as e:
            return f"PDF处理错误: {e}"

    def get_tools(self) -> List[FunctionTool]:
        r"""Get all available tools from this toolkit.
        
        Returns:
            List[FunctionTool]: List of available tools.
        """
        return [
            FunctionTool(self.extract_personal_info),
            FunctionTool(self.extract_contact_info),
            FunctionTool(self.extract_professional_info),
            FunctionTool(self.get_resume_content),
            FunctionTool(self.get_personal_statement),
            FunctionTool(self.extract_image_content),
            FunctionTool(self.extract_pdf_content),
            FunctionTool(self.get_image_file_path),
            FunctionTool(self.get_pdf_file_path),
            FunctionTool(self.list_image_files),
            FunctionTool(self.list_pdf_files),
            FunctionTool(self.search_information),
            FunctionTool(self.list_available_files),
            FunctionTool(self.get_enhanced_file_upload_instructions),
            FunctionTool(self.verify_file_exists),
            FunctionTool(self.extract_reimbursement_info),
            FunctionTool(self.get_all_reimbursement_info),
            FunctionTool(self.get_ocr_status),
            FunctionTool(self.clear_ocr_cache),
            FunctionTool(self.get_installation_guide),
            FunctionTool(self.find_files_by_keywords),
            FunctionTool(self.smart_extract_info),
        ]