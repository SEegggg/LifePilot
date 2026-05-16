import io
from typing import Any, Dict, List, Optional
from PIL import Image

# OCR相关导入
try:
    import pytesseract
    HAS_TESSERACT = True
except ImportError:
    HAS_TESSERACT = False

try:
    from paddleocr import PaddleOCR
    HAS_PADDLEOCR = True
except ImportError:
    HAS_PADDLEOCR = False

try:
    import easyocr
    HAS_EASYOCR = True
except ImportError:
    HAS_EASYOCR = False

try:
    import cv2
    import numpy as np
    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False

from pilot.toolkits.base import BaseToolkit
from pilot.toolkits.function_tool import FunctionTool


class OCRToolkit(BaseToolkit):
    r"""OCR文字识别工具包，支持多种OCR引擎"""

    def __init__(self):
        r"""Initialize the OCR toolkit."""
        self.ocr_engines = {}
        self._ocr_cache = {}  # OCR结果缓存
        self._init_ocr_engines()

    def _init_ocr_engines(self):
        """初始化可用的OCR引擎"""
        self.ocr_engines = {}
        
        # 初始化PaddleOCR（推荐，精度高）
        if HAS_PADDLEOCR:
            try:
                # 使用兼容性更好的参数
                self.ocr_engines['paddle'] = PaddleOCR(use_angle_cls=True, lang='ch')
                print("PaddleOCR 初始化成功")
            except Exception as e:
                print(f"PaddleOCR 初始化失败: {e}")
        
        # 初始化EasyOCR（备选方案）
        if HAS_EASYOCR:
            try:
                self.ocr_engines['easy'] = easyocr.Reader(['ch_sim', 'en'])
                print("EasyOCR 初始化成功")
            except Exception as e:
                print(f"EasyOCR 初始化失败: {e}")
        
        # Tesseract作为后备方案
        if HAS_TESSERACT:
            self.ocr_engines['tesseract'] = 'available'
            print("Tesseract OCR 可用")
        
        if not self.ocr_engines:
            print("警告: 未找到可用的OCR引擎，图片文字识别功能将不可用")

    def extract_text_from_image(self, image_path: str, use_cache: bool = True) -> str:
        r"""从图片中提取文字内容。
        
        Args:
            image_path (str): 图片文件路径
            use_cache (bool): 是否使用缓存，默认True
            
        Returns:
            str: 提取的文字内容
        """
        # 检查缓存
        if use_cache and image_path in self._ocr_cache:
            return self._ocr_cache[image_path]
        
        # 执行OCR识别
        ocr_text = self._perform_ocr_on_image(image_path)
        
        # 缓存结果
        if use_cache and ocr_text:
            self._ocr_cache[image_path] = ocr_text
        
        return ocr_text

    def extract_text_from_pdf_page(self, img_data: bytes, use_cache: bool = True) -> str:
        r"""从PDF页面图片中提取文字内容。
        
        Args:
            img_data (bytes): PDF页面的图片数据
            use_cache (bool): 是否使用缓存，默认True
            
        Returns:
            str: 提取的文字内容
        """
        # 为PDF页面生成缓存键
        import hashlib
        cache_key = f"pdf_page_{hashlib.md5(img_data).hexdigest()}"
        
        # 检查缓存
        if use_cache and cache_key in self._ocr_cache:
            return self._ocr_cache[cache_key]
        
        # 执行OCR识别
        ocr_text = self._perform_ocr_on_pdf_page(img_data)
        
        # 缓存结果
        if use_cache and ocr_text:
            self._ocr_cache[cache_key] = ocr_text
        
        return ocr_text

    def _perform_ocr_on_image(self, image_path: str) -> str:
        """对单张图片执行OCR识别"""
        if not self.ocr_engines:
            return "未找到可用的OCR引擎"
        
        # 预处理图片
        processed_img = self._preprocess_image(image_path)
        
        # 优先使用PaddleOCR
        if 'paddle' in self.ocr_engines:
            try:
                result = self.ocr_engines['paddle'].ocr(image_path, cls=True)
                text_lines = []
                if result and result[0]:
                    for line in result[0]:
                        if line and len(line) >= 2:
                            text_lines.append(line[1][0])
                return '\n'.join(text_lines)
            except Exception as e:
                print(f"PaddleOCR 识别失败: {e}")
        
        # 备选：使用EasyOCR
        if 'easy' in self.ocr_engines:
            try:
                results = self.ocr_engines['easy'].readtext(image_path)
                text_lines = [result[1] for result in results]
                return '\n'.join(text_lines)
            except Exception as e:
                print(f"EasyOCR 识别失败: {e}")
        
        # 最后备选：使用Tesseract
        if 'tesseract' in self.ocr_engines and HAS_TESSERACT:
            try:
                if processed_img is not None:
                    img = Image.fromarray(processed_img)
                else:
                    img = Image.open(image_path)
                
                # 尝试中英文混合识别
                text = pytesseract.image_to_string(img, lang='chi_sim+eng')
                return text.strip()
            except Exception as e:
                print(f"Tesseract OCR 识别失败: {e}")
        
        return ""

    def _perform_ocr_on_pdf_page(self, img_data: bytes) -> str:
        """对PDF页面图片执行OCR识别"""
        if not self.ocr_engines:
            return ""
        
        try:
            # 优先使用PaddleOCR
            if 'paddle' in self.ocr_engines:
                try:
                    result = self.ocr_engines['paddle'].ocr(img_data, cls=True)
                    text_lines = []
                    if result and result[0]:
                        for line in result[0]:
                            if line and len(line) >= 2:
                                text_lines.append(line[1][0])
                    return '\n'.join(text_lines)
                except Exception as e:
                    print(f"PaddleOCR PDF识别失败: {e}")
            
            # 备选：使用EasyOCR
            if 'easy' in self.ocr_engines:
                try:
                    # EasyOCR需要先将bytes转为numpy数组
                    import numpy as np
                    nparr = np.frombuffer(img_data, np.uint8)
                    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR) if HAS_OPENCV else None
                    
                    if img is not None:
                        results = self.ocr_engines['easy'].readtext(img)
                        text_lines = [result[1] for result in results]
                        return '\n'.join(text_lines)
                except Exception as e:
                    print(f"EasyOCR PDF识别失败: {e}")
            
            # 最后备选：使用Tesseract
            if 'tesseract' in self.ocr_engines and HAS_TESSERACT:
                try:
                    img = Image.open(io.BytesIO(img_data))
                    text = pytesseract.image_to_string(img, lang='chi_sim+eng')
                    return text.strip()
                except Exception as e:
                    print(f"Tesseract PDF识别失败: {e}")
                    
        except Exception as e:
            print(f"PDF页面OCR识别出错: {e}")
        
        return ""

    def _preprocess_image(self, image_path: str):
        """预处理图片以提高OCR识别率"""
        if not HAS_OPENCV:
            return None
        
        try:
            # 读取图片
            img = cv2.imread(image_path)
            if img is None:
                return None
            
            # 转为灰度图
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            # 去噪
            denoised = cv2.medianBlur(gray, 3)
            
            # 自适应二值化
            binary = cv2.adaptiveThreshold(
                denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                cv2.THRESH_BINARY, 11, 2
            )
            
            return binary
        except Exception as e:
            print(f"图片预处理失败: {e}")
            return None

    def get_ocr_status(self) -> Dict[str, Any]:
        r"""获取OCR引擎状态信息。
        
        Returns:
            Dict[str, Any]: OCR引擎状态和建议
        """
        status = {
            'available_engines': list(self.ocr_engines.keys()),
            'recommended_install': [],
            'current_best': None
        }
        
        if 'paddle' in self.ocr_engines:
            status['current_best'] = 'PaddleOCR (推荐)'
        elif 'easy' in self.ocr_engines:
            status['current_best'] = 'EasyOCR'
        elif 'tesseract' in self.ocr_engines:
            status['current_best'] = 'Tesseract'
        
        # 推荐安装的库
        if not HAS_PADDLEOCR:
            status['recommended_install'].append('paddlepaddle paddleocr')
        if not HAS_EASYOCR:
            status['recommended_install'].append('easyocr')
        if not HAS_TESSERACT:
            status['recommended_install'].append('pytesseract')
        if not HAS_OPENCV:
            status['recommended_install'].append('opencv-python')
            
        return status

    def clear_cache(self):
        r"""清除OCR缓存。"""
        self._ocr_cache.clear()
        print("OCR缓存已清除")

    def get_installation_guide(self) -> str:
        r"""获取OCR库安装指南。
        
        Returns:
            str: 安装指南
        """
        guide = """
OCR功能安装指南:

1. PaddleOCR (推荐，中文识别效果最好):
   pip install paddlepaddle
   pip install paddleocr

2. EasyOCR (多语言支持):
   pip install easyocr

3. Tesseract (经典OCR引擎):
   pip install pytesseract
   
   Windows用户还需要下载安装Tesseract-OCR:
   https://github.com/UB-Mannheim/tesseract/wiki
   
   Mac用户:
   brew install tesseract
   
   Ubuntu用户:
   sudo apt-get install tesseract-ocr tesseract-ocr-chi-sim

4. 图像处理支持:
   pip install opencv-python

安装完成后重启程序即可使用OCR功能。
        """
        return guide.strip()

    def test_ocr_engine(self, image_path: str) -> Dict[str, str]:
        r"""测试所有可用的OCR引擎。
        
        Args:
            image_path (str): 测试图片路径
            
        Returns:
            Dict[str, str]: 各引擎的识别结果
        """
        results = {}
        
        # 测试PaddleOCR
        if 'paddle' in self.ocr_engines:
            try:
                result = self.ocr_engines['paddle'].ocr(image_path, cls=True)
                text_lines = []
                if result and result[0]:
                    for line in result[0]:
                        if line and len(line) >= 2:
                            text_lines.append(line[1][0])
                results['PaddleOCR'] = '\n'.join(text_lines)
            except Exception as e:
                results['PaddleOCR'] = f"识别失败: {e}"
        
        # 测试EasyOCR
        if 'easy' in self.ocr_engines:
            try:
                ocr_results = self.ocr_engines['easy'].readtext(image_path)
                text_lines = [result[1] for result in ocr_results]
                results['EasyOCR'] = '\n'.join(text_lines)
            except Exception as e:
                results['EasyOCR'] = f"识别失败: {e}"
        
        # 测试Tesseract
        if 'tesseract' in self.ocr_engines and HAS_TESSERACT:
            try:
                img = Image.open(image_path)
                text = pytesseract.image_to_string(img, lang='chi_sim+eng')
                results['Tesseract'] = text.strip()
            except Exception as e:
                results['Tesseract'] = f"识别失败: {e}"
        
        return results

    def get_tools(self) -> List[FunctionTool]:
        r"""Get all available tools from this toolkit.
        
        Returns:
            List[FunctionTool]: List of available tools.
        """
        return [
            FunctionTool(self.extract_text_from_image),
            FunctionTool(self.extract_text_from_pdf_page),
            FunctionTool(self.get_ocr_status),
            FunctionTool(self.clear_cache),
            FunctionTool(self.get_installation_guide),
            FunctionTool(self.test_ocr_engine),
        ]