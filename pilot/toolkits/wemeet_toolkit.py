import os
import platform
import subprocess
import time
import base64
import io
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from pilot.logger import get_logger
from pilot.toolkits.action_toolkit import ActionToolkit
from pilot.toolkits.function_tool import FunctionTool
from pilot.utils import MCPServer, dependencies_required
from pilot.utils.fast_tool_selector import FastToolSelector
from pilot.models import ModelFactory
from pilot.types import ModelPlatformType, ModelType
from pilot.messages import BaseMessage

logger = get_logger(__name__)


@MCPServer()
class WeMeetToolkit(ActionToolkit):
    r"""腾讯会议自动化工具包 - Tencent Meeting (WeMeet) automation toolkit.
    
    主要功能 Main functions:
    - 预定会议 Schedule meetings with custom title, time and duration
    - 快速会议 Quick meeting scheduling
    - 加入会议 Join existing meetings
    - 复制会议信息 Copy meeting information
    - 打开腾讯会议应用 Open Tencent Meeting application
    - 参数提取 Extract meeting parameters from user instructions
    - LLM辅助提取 LLM-assisted parameter and keyword extraction
    - 功能测试 Testing and validation utilities
    
    新增功能 New functions (migrated from run_qwen_test.py):
    - extract_meeting_parameters() - 正则表达式参数提取
    - extract_meeting_parameters_with_llm() - LLM参数提取
    - extract_key_operations_with_llm() - LLM关键操作提取
    - test_llm_parameter_extraction() - 参数提取测试
    
    关键词 Keywords: 会议, 预定, 安排, 腾讯会议, meeting, schedule, book, arrange
    """

    @dependencies_required('pyautogui', 'pyperclip')
    def __init__(self, timeout: Optional[float] = None):
        r"""Initialize the WeMeetToolkit.
        
        Args:
            timeout (Optional[float]): Timeout for operations in seconds.
                (default: :obj:`None`)
        """
        import pyperclip
        import pyautogui
        
        # 调用ActionToolkit的初始化方法
        super().__init__(timeout=timeout)
        self.pyperclip = pyperclip
        self.pyautogui = pyautogui
        
        # 获取用户屏幕分辨率并计算缩放倍率
        # Qwen VL模型的默认分辨率是1280x800
        screen_size = pyautogui.size()
        self.screen_width = screen_size.width
        self.screen_height = screen_size.height
        # self.x_scale_factor = 1.00
        self.x_scale_factor = self.screen_width / 1280.0
        # self.y_scale_factor = 1.00
        self.y_scale_factor = self.screen_height / 800.0
        
        logger.info(f"Screen resolution: {self.screen_width}x{self.screen_height}")
        logger.info(f"Scale factors - X: {self.x_scale_factor:.2f}, Y: {self.y_scale_factor:.2f}")
        
        # Import additional dependencies for enhanced functionality
        try:
            from PIL import Image
            import pytesseract
            
            # Set tesseract executable path
            tesseract_path = r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"
            if os.path.exists(tesseract_path):
                pytesseract.pytesseract.tesseract_cmd = tesseract_path
                logger.info(f"Tesseract configured at: {tesseract_path}")
            else:
                logger.warning(f"Tesseract not found at: {tesseract_path}")
                
            self.pytesseract = pytesseract
            self.Image = Image
            self.has_ocr = True
            logger.info("OCR functionality enabled")
        except ImportError:
            self.has_ocr = False
            logger.warning("OCR functionality disabled - install pytesseract and PIL for better text detection")
        
        # Initialize Qwen VL model for visual button recognition
        try:
            self.vision_model = ModelFactory.create(
                model_platform=ModelPlatformType.QWEN,
                model_type=ModelType.QWEN_VL_MAX,
                model_config_dict={"temperature": 0.1}
            )
            self.has_vision_model = True
            logger.info("Qwen VL model initialized for visual button recognition")
        except Exception as e:
            self.has_vision_model = False
            logger.warning(f"Failed to initialize Qwen VL model: {e}")
        
        # Initialize WeMeet paths
        self._init_wemeet_paths()
        
        # 延迟初始化FastToolSelector（在第一次使用时初始化）
        self.fast_tool_selector = None
        self._fast_tool_selector_initialized = False
    
    def take_screenshot(self, region=None):
        """Take a screenshot of the screen or specified region.
        
        Args:
            region (tuple, optional): (left, top, width, height) for region capture
            
        Returns:
            PIL.Image: Screenshot image
        """
        return self.pyautogui.screenshot(region=region)
    
    def hotkey(self, *keys):
        """Press a combination of keys.
        
        Args:
            *keys: Keys to press in combination
            
        Returns:
            str: Result message
        """
        try:
            self.pyautogui.hotkey(*keys)
            return f"Pressed hotkey: {'+'.join(keys)}"
        except Exception as e:
            return f"Error pressing hotkey: {e}"
    
    def type_text(self, text, interval=0.05):
        """Type text with specified interval.
        
        Args:
            text (str): Text to type
            interval (float): Interval between keystrokes
            
        Returns:
            str: Result message
        """
        try:
            self.pyautogui.write(text, interval=interval)
            return f"Typed text: {text}"
        except Exception as e:
            return f"Error typing text: {e}"
    
    def press_key(self, key):
        """Press a single key.
        
        Args:
            key (str): Key to press
            
        Returns:
            str: Result message
        """
        try:
            self.pyautogui.press(key)
            return f"Pressed key: {key}"
        except Exception as e:
            return f"Error pressing key: {e}"
    
    def double_click(self, x, y, description=""):
        """Double-click at specified coordinates.
        
        Args:
            x (int): X coordinate
            y (int): Y coordinate
            description (str): Description for logging
            
        Returns:
            str: Result message
        """
        try:
            self.pyautogui.doubleClick(x, y)
            logger.info(f"Double-clicked at ({x}, {y}) - {description}")
            return f"Double-clicked at ({x}, {y}) - {description}"
        except Exception as e:
            logger.error(f"Error double-clicking at ({x}, {y}): {e}")
            return f"Error double-clicking: {e}"
    
    def _init_wemeet_paths(self):
        """Initialize WeMeet application paths."""
        # Common WeMeet application paths
        self.wemeet_paths = {
            "Windows": [
                r"C:\Program Files\Tencent\WeMeet\WeMeetApp.exe"
                # r"E:\Tencent\WeMeet\WeMeetApp.exe",
                # r"C:\Program Files (x86)\Tencent\WeMeet\wemeetapp.exe",
                # r"C:\Users\{username}\AppData\Local\Tencent\WeMeet\wemeetapp.exe",
                # r"C:\Users\{username}\AppData\Roaming\Tencent\WeMeet\wemeetapp.exe"
            ],
            "Darwin": [
                "/Applications/WeMeet.app",
                "/Applications/Tencent Meeting.app"
            ],
            "Linux": [
                "/usr/bin/wemeet",
                "/opt/wemeet/wemeetapp"
            ]
        }

    def _find_wemeet_executable(self) -> Optional[str]:
        r"""Find the WeMeet executable path on the system.
        
        Returns:
            Optional[str]: Path to WeMeet executable if found, None otherwise.
        """
        system = platform.system()
        paths = self.wemeet_paths.get(system, [])
        
        # Replace {username} placeholder on Windows
        if system == "Windows":
            username = os.getenv("USERNAME", "")
            paths = [path.replace("{username}", username) for path in paths]
        
        for path in paths:
            if os.path.exists(path):
                logger.info(f"Found WeMeet at: {path}")
                return path
        
        logger.warning("WeMeet executable not found in common locations")
        return None

    def _take_screenshot_and_find_text(self, target_texts: List[str], region=None) -> Optional[tuple]:
        r"""Take screenshot and use OCR to find text locations.
        
        Args:
            target_texts (List[str]): List of texts to search for.
            region (tuple, optional): Region to capture (left, top, width, height).
        
        Returns:
            Optional[tuple]: (x, y) coordinates of found text, or None if not found.
        """
        if not self.has_ocr:
            return None
            
        try:
            import pytesseract
            from PIL import Image
            
            # Take screenshot
            screenshot = self.take_screenshot(region=region)
            screenshot = screenshot.resize((2560,1600))
            
            # Use OCR to extract text and locations
            ocr_data = pytesseract.image_to_data(screenshot, output_type=pytesseract.Output.DICT)
            
            # Search for target texts
            for i, text in enumerate(ocr_data['text']):
                if text.strip() and any(target in text for target in target_texts):
                    x = ocr_data['left'][i] + ocr_data['width'][i] // 2
                    y = ocr_data['top'][i] + ocr_data['height'][i] // 2
                    
                    # Apply dynamic scale factors based on screen resolution
                    x, y = int(x * self.x_scale_factor), int(y * self.y_scale_factor)
                    
                    # Adjust coordinates if region was specified
                    if region:
                        x += region[0]
                        y += region[1]
                    
                    return (x, y)
            
            return None
            
        except Exception as e:
            logger.warning(f"OCR text search failed: {e}")
            return None

    def _wait_for_element(self, target_texts: List[str], timeout: int = 10) -> bool:
        r"""Wait for an element with specific text to appear on screen.
        
        Args:
            target_texts (List[str]): List of texts to wait for.
            timeout (int): Maximum time to wait in seconds.
        
        Returns:
            bool: True if element found, False if timeout.
        """
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            if self._take_screenshot_and_find_text(target_texts):
                return True
            time.sleep(1)
        
        return False

    def _click_text_element(self, target_texts: List[str], region=None) -> bool:
        r"""Find and click an element containing specific text.
        
        Args:
            target_texts (List[str]): List of texts to search for.
            region (tuple, optional): Region to search in.
        
        Returns:
            bool: True if element found and clicked, False otherwise.
        """
        coordinates = self._take_screenshot_and_find_text(target_texts, region)
        if coordinates:
            self.click(coordinates[0], coordinates[1])
            return True
        return False
    
    def _image_to_base64(self, image) -> str:
        r"""Convert PIL Image to base64 string.
        
        Args:
            image: PIL Image object
            
        Returns:
            str: Base64 encoded image string
        """
        buffer = io.BytesIO()
        image.save(buffer, format='PNG')
        img_str = base64.b64encode(buffer.getvalue()).decode()
        return img_str
    
    def _find_button_with_vision_model(self, target_texts: List[str], region=None) -> Optional[Tuple[int, int]]:
        r"""Use Qwen VL model to find button locations on screen.
        
        Args:
            target_texts (List[str]): List of button texts to search for.
            region (tuple, optional): Region to capture (left, top, width, height).
        
        Returns:
            Optional[Tuple[int, int]]: (x, y) coordinates of found button, or None if not found.
        """
        if not self.has_vision_model:
            logger.warning("Vision model not available, falling back to OCR")
            return self._take_screenshot_and_find_text(target_texts, region)
        
        try:
            # Take screenshot
            screenshot = self.take_screenshot(region=region)
            # screenshot = screenshot.resize((1280,800))
            
            # Convert image to base64           2
            img_base64 = self._image_to_base64(screenshot)
            
            # Create prompt for button detection
            button_list = "、".join(target_texts)
            prompt = f"""请仔细分析这张腾讯会议界面的截图，找到包含以下任一文字的按钮：{button_list}
            
请按照以下格式返回结果：
1. 如果找到了按钮，请只返回第一个找到的按钮："找到按钮：[按钮文字] 位置：(x坐标, y坐标)"
2. 如果没有找到按钮，请返回："未找到按钮"

重要要求：
- 只返回第一个找到的目标按钮，不要分析其他按钮
- 坐标必须是精确的像素坐标，不要使用"大约"等词语
- 坐标应该是按钮中心点的像素坐标
- 图片左上角为(0,0)，向右为x轴正方向，向下为y轴正方向
- 按钮可能是蓝色、灰色或其他颜色
- 按钮文字可能是中文或英文
- 请优先查找预定会议、Schedule Meeting等相关按钮"""
            
            # Create OpenAI message with image
            message = {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": prompt
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{img_base64}"
                        }
                    }
                ]
            }
            
            # Get response from vision model
            response = self.vision_model.run([message])
            
            # Check if response is valid (ChatCompletion object)
            if not response or not hasattr(response, 'choices') or not response.choices:
                logger.warning("Vision model returned empty or invalid response")
                return None
                
            # Extract content from ChatCompletion object
            response_text = response.choices[0].message.content
            if not response_text:
                logger.warning("Vision model returned empty content")
                return None
            logger.info(f"Vision model response: {response_text}")
            
            # Parse coordinates from response
            if "找到按钮" in response_text and "位置：" in response_text:
                try:
                    # Extract coordinates using regex or string parsing
                    import re
                    # Try to match coordinates with optional "大约" or other text
                    coord_match = re.search(r'位置：\s*\([^\d]*?(\d+)\s*,\s*(\d+)\s*\)', response_text)
                    if coord_match:
                        x, y = int(coord_match.group(1)), int(coord_match.group(2))
                        
                        # Apply dynamic scale factors based on screen resolution
                        x, y = int(x * self.x_scale_factor), int(y * self.y_scale_factor)
                        
                        # Adjust coordinates if region was specified
                        if region:
                            x += region[0]
                            y += region[1]
                        
                        logger.info(f"Vision model found button at: ({x}, {y}) (doubled coordinates)")
                        return (x, y)
                except Exception as e:
                    logger.warning(f"Failed to parse coordinates from vision model response: {e}")
            
            logger.info("Vision model did not find the target button")
            return None
            
        except Exception as e:
            logger.warning(f"Vision model button detection failed: {e}")
            # Fallback to OCR
            return self._take_screenshot_and_find_text(target_texts, region)
    
    def _click_button_with_vision_model(self, target_texts: List[str], region=None) -> bool:
        r"""Find and click a button using Qwen VL model.
        
        Args:
            target_texts (List[str]): List of button texts to search for.
            region (tuple, optional): Region to search in.
        
        Returns:
            bool: True if button found and clicked, False otherwise.
        """
        coordinates = self._find_button_with_vision_model(target_texts, region)
        if coordinates:
            self.click(coordinates[0], coordinates[1], f"视觉模型找到的按钮: {target_texts[0]}")
            return True
        return False

    def handle_login(self) -> str:
        r"""Handle WeMeet login process if needed.
        
        Returns:
            str: Login status message.
        """
        try:
            logger.info("Checking if login is required...")
            
            # Wait for interface to load
            self.wait(3)
            
            # Look for login-related elements
            login_texts = ['登录', 'Login', '立即登录', 'Sign In', '微信登录', 'WeChat Login']
            
            if self.has_ocr:
                login_coords = self._take_screenshot_and_find_text(login_texts)
                if login_coords:
                    logger.info(f"Found login button at: {login_coords}")
                    self.click(login_coords[0], login_coords[1], "登录按钮")
                    self.wait(5)  # Wait for login process
                    
                    # Check if login was successful by looking for main interface elements
                    main_interface_texts = ['快速会议', 'Quick Meeting', '预定会议', 'Schedule Meeting', '加入会议', 'Join Meeting']
                    if self._wait_for_element(main_interface_texts, timeout=15):
                        return "Login successful - main interface loaded"
                    else:
                        return "Login attempted but main interface not detected"
                else:
                    # Check if we're already logged in
                    main_interface_texts = ['快速会议', 'Quick Meeting', '预定会议', 'Schedule Meeting', '加入会议', 'Join Meeting']
                    if self._take_screenshot_and_find_text(main_interface_texts):
                        return "Already logged in - main interface detected"
                    else:
                        return "No login button found and main interface not detected"
            else:
                # Fallback: try keyboard shortcuts and Tab navigation
                logger.info("Trying keyboard shortcuts for login...")
                
                # Try common login shortcuts
                self.hotkey('ctrl', 'l')  # Common login shortcut
                self.wait(1)
                
                # Try Enter key (if login button is focused)
                self.press_key('enter')
                self.wait(2)
                
                # Try Tab navigation to find login button
                for _ in range(10):  # Try up to 10 tabs
                    self.press_key('tab')
                    self.wait(0.3)
                    self.press_key('enter')
                    self.wait(1)
                    # Check if login was successful by looking for main interface
                    if self._check_login_success():
                        break
                    
                    # Simple check - if interface changes significantly, assume login worked
                    break
                
                return "Login attempted using coordinate-based approach"
                
        except Exception as e:
            logger.error(f"Error handling login: {e}")
            return f"Error handling login: {e}"

    def open_wemeet(self) -> str:
        r"""Open Tencent Meeting application.
        
        Returns:
            str: Success or error message.
        """
        try:
            system = platform.system()
            wemeet_path = self._find_wemeet_executable()
            
            if wemeet_path:
                # 使用ActionToolkit的open_app方法
                result = self.open_app(wemeet_path)
                
                # Wait for app to fully load
                self.wait(3)
                
                return result
            else:
                # Try alternative methods using ActionToolkit methods
                if system == "Windows":
                    # Try to open via Windows start menu search
                    self.press_key('win')
                    self.wait(1)
                    self.type_text('腾讯会议')
                    self.wait(1)
                    self.press_key('enter')
                    self.wait(5)
                    
                    return "Attempted to open WeMeet via Windows search"
                elif system == "Darwin":
                    # Try Spotlight search on macOS
                    self.hotkey('cmd', 'space')
                    self.wait(1)
                    self.type_text('WeMeet')
                    self.wait(1)
                    self.press_key('enter')
                    self.wait(3)
                    return "Attempted to open WeMeet via Spotlight search"
                else:
                    return "Error: WeMeet not found and no alternative method available"
                    
        except Exception as e:
            logger.error(f"Error opening WeMeet: {e}")
            return f"Error opening WeMeet: {e}"

    def schedule_quick_meeting(self, copy_meeting_info: bool = False) -> str:
        r"""快速会议 - Start an instant meeting in WeMeet.
        
        主要功能：创建快速会议，立即开始会议无需预约。
        Primary function: Create instant meeting, start immediately without scheduling.
        
        完整流程 Complete workflow:
        1. 打开腾讯会议应用 Open WeMeet application
        2. 点击快速会议按钮 Click quick meeting button
        3. 立即创建并进入会议 Instantly create and enter meeting
        4. 复制会议信息到剪贴板 Copy meeting info to clipboard (if copy_meeting_info is True)
        
        Args:
            copy_meeting_info (bool): 是否复制会议信息 Whether to copy meeting info. Default is False.
        
        Returns:
            str: Success or error message with meeting details.
        """
        try:
            from datetime import datetime, timedelta
            
            # Get current time and format meeting details
            current_time = datetime.now()
            start_time = current_time.strftime("%Y-%m-%d %H:%M:%S")
            end_time = (current_time + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
            
            # Step 1: First ensure WeMeet is open
            logger.info("Opening WeMeet application...")
            self.open_wemeet()
            # self.wait(3)
            
            # Step 2: Look for and click "快速会议" or "Quick Meeting" button
            logger.info("Looking for Quick Meeting button...")
            quick_meeting_texts = ['快速会议', 'Quick Meeting']
            
            found_quick_meeting = False
            
            # Try using vision model first
            if self._click_button_with_vision_model(quick_meeting_texts):
                found_quick_meeting = True
                logger.info("Found and clicked Quick Meeting button using vision model")
            # Fallback to OCR
            elif self._click_text_element(quick_meeting_texts):
                found_quick_meeting = True
                logger.info("Found and clicked Quick Meeting button using OCR")
            
            if not found_quick_meeting:
                # Try alternative approach - use keyboard shortcuts
                logger.info("Quick Meeting button not found, trying keyboard shortcuts...")
                self.hotkey('ctrl', 'n')
                self.wait(1)
            
            # Step 3: Wait for meeting to be created
            logger.info("Waiting for meeting interface...")
            self.wait(3)
            
            # Step 4: Copy meeting info if requested
            if copy_meeting_info:
                logger.info("Looking for Invite button...")
                
                invite_texts = ['邀请', 'Invite', '邀请他人', 'Invite Others']
                found_invite = False
                
                # Try using vision model first
                if self._click_button_with_vision_model(invite_texts):
                    found_invite = True
                    logger.info("Found and clicked Invite button using vision model")
                # Fallback to OCR
                elif self._click_text_element(invite_texts):
                    found_invite = True
                    logger.info("Found and clicked Invite button using OCR")
                
                if not found_invite:
                    logger.warning("Invite button not found, trying Tab navigation...")
                    # Try Tab navigation to find invite button
                    for _ in range(10):
                        self.press_key('tab')
                        self.wait(0.3)
                        self.press_key('enter')
                        self.wait(1)
                        # Check if invite dialog opened by looking for copy button
                        copy_texts = ['复制全部信息', 'Copy All Info', '复制', 'Copy']
                        if self._take_screenshot_and_find_text(copy_texts) or self._find_button_with_vision_model(copy_texts):
                            found_invite = True
                            break
                logger.info("Looking for Copy All Info button...")
                self.wait(2)
                
                copy_texts = ['复制全部信息', 'Copy All Info', '复制会议信息', 'Copy Meeting Info']
                found_copy = False
                
                # Try using vision model first
                if self._click_button_with_vision_model(copy_texts):
                    found_copy = True
                    logger.info("Found and clicked Copy All Info button using vision model")
                # Fallback to OCR
                elif self._click_text_element(copy_texts):
                    found_copy = True
                    logger.info("Found and clicked Copy All Info button using OCR")
                
                if not found_copy:
                    logger.warning("Copy All Info button not found, trying broader search...")
                    # Try broader copy button search
                    broader_copy_texts = ['复制', 'Copy', '复制链接', 'Copy Link', '分享', 'Share']
                    if self._click_button_with_vision_model(broader_copy_texts) or self._click_text_element(broader_copy_texts):
                        found_copy = True
                        logger.info("Found and clicked copy button using broader search")
                
                # Step 5: Verify copy operation and get clipboard content
                if found_copy:
                    self.wait(2)  # Wait for copy operation to complete
                    try:
                        clipboard_content = self.pyperclip.paste()
                        if clipboard_content and len(clipboard_content) > 10:
                            logger.info("Quick meeting created and info copied successfully")
                            return f"快速会议创建成功并已复制会议信息！\n\n会议信息:\n{clipboard_content}"
                        else:
                            return "快速会议创建成功，但复制的会议信息可能为空，请手动复制"
                    except Exception as e:
                        logger.warning(f"Failed to get clipboard content: {e}")
                        return "快速会议创建成功，复制操作完成，但无法验证剪贴板内容"
                else:
                    return "快速会议创建成功，但未能找到复制按钮，请手动复制会议信息"
            else:
                logger.info("Quick meeting created successfully, skipping copy operation")
                return "快速会议创建成功！"
            
        except Exception as e:
            logger.error(f"Error scheduling quick meeting: {e}")
            return f"Error scheduling quick meeting: {e}"

    def copy_meeting_info(self) -> str:
        r"""Copy meeting information to clipboard.
        
        This function looks for and clicks the "复制全部信息"
        button in WeMeet interface using multiple strategies.
        
        Returns:
            str: Success message with copied content or error message.
        """
        try:
            # Wait for meeting interface to be ready before attempting to copy
            logger.info("Waiting for meeting interface to be ready...")
            self.wait(3)
            
            # Strategy 1: Use OCR to find copy button
            logger.info("Looking for copy meeting info button...")
            
            # First try OCR to find copy-related buttons
            copy_button_texts = [
                "复制全部信息", "复制会议信息", "复制", "Copy", "copy", 
                "复制链接", "复制邀请", "Copy Link", "Copy Invitation",
                "分享", "Share", "邀请", "Invite"
            ]
            
            found_copy_button = False
            
            if self.has_ocr:
                logger.info("Using OCR to find copy button...")
                
                # Enhanced copy button text search
                copy_button_texts = [
                    "复制全部信息", "复制会议信息", "复制", "Copy", "copy", 
                    "复制链接", "复制邀请", "Copy Link", "Copy Invitation",
                    "分享", "Share", "邀请", "Invite", "复制会议链接",
                    "Copy Meeting Link", "复制详情", "Copy Details",
                    "复制邀请函", "Copy Invitation", "获取链接", "Get Link"
                ]
                
                copy_coords = self._take_screenshot_and_find_text(copy_button_texts)
                if copy_coords:
                    logger.info(f"Found copy button at coordinates: {copy_coords}")
                    self.click(copy_coords[0], copy_coords[1], "OCR找到的复制按钮")
                    self.wait(3)  # Wait longer after clicking copy button
                    found_copy_button = True
                    logger.info("Successfully found and clicked copy button using OCR")
                else:
                    logger.info("OCR did not find copy button, trying coordinate-based approach")
            
            # Strategy 2: Enhanced fallback approaches without fixed coordinates
            if not found_copy_button:
                logger.info("OCR failed, trying enhanced fallback approaches...")
                
                # Try keyboard shortcuts for copying
                logger.info("Trying keyboard shortcuts for copying...")
                copy_shortcuts = [
                    ['ctrl', 'c'],          # Standard copy
                    ['ctrl', 'shift', 'c'], # Alternative copy
                    ['ctrl', 'a', 'ctrl', 'c'],  # Select all then copy
                ]
                
                for shortcut in copy_shortcuts:
                    logger.info(f"Trying copy shortcut: {'+'.join(shortcut)}")
                    if len(shortcut) == 4:  # For ctrl+a, ctrl+c sequence
                        self.hotkey(shortcut[0], shortcut[1])
                        self.wait(0.5)
                        self.hotkey(shortcut[2], shortcut[3])
                    else:
                        self.hotkey(*shortcut)
                    self.wait(2)
                    
                    # Check if copy was successful
                    try:
                        clipboard_content = self.pyperclip.paste()
                        if clipboard_content and len(clipboard_content) > 10:
                            meeting_keywords = [
                                '会议', 'meeting', '会议号', 'id', '链接', 'link',
                                '时间', 'time', '主题', 'topic', '密码', 'password'
                            ]
                            if any(keyword in clipboard_content.lower() for keyword in meeting_keywords):
                                found_copy_button = True
                                logger.info(f"Copy successful using keyboard shortcut: {'+'.join(shortcut)}")
                                break
                    except Exception as e:
                        logger.warning(f"Failed to verify clipboard after shortcut: {e}")
                
                # Try Tab navigation to find copy button
                if not found_copy_button:
                    logger.info("Trying Tab navigation to find copy button...")
                    
                    # Try Tab navigation to find the copy button
                    for _ in range(15):  # Try up to 15 tabs
                        self.press_key('tab')
                        self.wait(0.3)
                        self.press_key('enter')
                        self.wait(0.5)
                        
                        # Check if copy was successful by checking clipboard
                        try:
                            clipboard_content = self.pyperclip.paste()
                            meeting_keywords = [
                                '会议', 'meeting', '会议号', 'id', '链接', 'link',
                                '时间', 'time', '主题', 'topic', '密码', 'password'
                            ]
                            if clipboard_content and any(keyword in clipboard_content.lower() for keyword in meeting_keywords):
                                found_copy_button = True
                                logger.info("Copy successful using Tab navigation")
                                break
                        except Exception as e:
                            logger.warning(f"Failed to verify clipboard after Tab navigation: {e}")
                
                # Final fallback: warn if all methods failed
                if not found_copy_button:
                    logger.warning("All copy button detection methods failed")
                    return "会议信息复制失败 - 无法找到复制按钮，请手动复制会议信息"
                 
                 
            # Get the final result
            if found_copy_button:
                try:
                    clipboard_content = self.pyperclip.paste()
                    if clipboard_content and len(clipboard_content) > 10:
                        return f"会议信息复制成功！\n复制的内容:\n{clipboard_content[:200]}..."
                    else:
                        return "复制操作完成，但剪贴板内容可能为空，请检查"
                except Exception as e:
                    logger.warning(f"Failed to get final clipboard content: {e}")
                    return "复制操作完成，但无法验证剪贴板内容"
            else:
                return "会议信息复制失败 - 所有方法都未能成功复制"
            

                
        except Exception as e:
            logger.error(f"Error copying meeting info: {e}")
            return f"复制会议信息时发生错误: {e}"

    def join_meeting(self, meeting_id: str) -> str:
        r"""Join a meeting with the given meeting ID.
        
        Args:
            meeting_id (str): The meeting ID to join.
        
        Returns:
            str: Success or error message.
        """
        try:
            if not meeting_id:
                return "Error: Meeting ID cannot be empty"
            
            logger.info(f"Starting join meeting process for meeting ID: {meeting_id}")
            
            # Step 1: Open WeMeet application
            self.open_wemeet()
            # self.wait(3)
            
            # Step 2: Find and click the first "加入会议" button (main interface)
            join_button_texts = ['加入会议', 'Join Meeting', '参加会议']
            first_join_coords = None
            first_join_success = False
            
            # Try vision model first
            if self.has_vision_model:
                first_join_coords = self._find_button_with_vision_model(join_button_texts)
                if first_join_coords:
                    logger.info(f"Vision model found first '加入会议' button at: {first_join_coords}")
                    self.click(first_join_coords[0], first_join_coords[1], "视觉模型找到的加入会议按钮")
                    self.wait(2)
                    first_join_success = True
                else:
                    logger.info("Vision model failed to find first '加入会议' button")
            
            # Try OCR fallback if vision model failed
            if not first_join_success and self.has_ocr:
                first_join_coords = self._take_screenshot_and_find_text(join_button_texts)
                if first_join_coords:
                    logger.info(f"OCR found first '加入会议' button at: {first_join_coords}")
                    self.click(first_join_coords[0], first_join_coords[1], "OCR找到的加入会议按钮")
                    self.wait(2)
                    first_join_success = True
                else:
                    logger.info("OCR failed to find first '加入会议' button")
            
            # Fixed coordinate fallback for first join button (doubled coordinates)
            if not first_join_success:
                logger.info("Using fixed coordinates for first '加入会议' button")
                first_join_coords = (400, 600)  # Doubled coordinates
                self.click(first_join_coords[0], first_join_coords[1], "固定坐标的加入会议按钮")
                self.wait(2)
                first_join_success = True
            
            # Step 3: Input meeting ID
            logger.info(f"Typing meeting ID: {meeting_id}")
            self.type_text(meeting_id, interval=0.1)
            self.wait(1)
            
            # Step 4: Find and click the second "加入会议" button (in dialog)
            # This button should have different coordinates than the first one
            second_join_coords = None
            
            # Try vision model for second join button
            if self.has_vision_model:
                second_join_coords = self._find_button_with_vision_model(join_button_texts)
                if second_join_coords:
                    # Check if coordinates are different from first button (within 50 pixels)
                    if first_join_coords and abs(second_join_coords[0] - first_join_coords[0]) < 50 and abs(second_join_coords[1] - first_join_coords[1]) < 50:
                        logger.warning(f"Second join button coordinates {second_join_coords} too close to first button {first_join_coords}, using Enter key instead")
                        self.press_key('enter')
                        self.wait(2)
                    else:
                        logger.info(f"Vision model found second '加入会议' button at: {second_join_coords}")
                        self.click(second_join_coords[0], second_join_coords[1], "视觉模型找到的第二个加入会议按钮")
                        self.wait(2)
                else:
                    logger.info("Vision model failed to find second '加入会议' button")
            
            # Try OCR fallback for second join button if vision model failed
            if not second_join_coords and self.has_ocr:
                second_join_coords = self._take_screenshot_and_find_text(join_button_texts)
                if second_join_coords:
                    # Check if coordinates are different from first button
                    if first_join_coords and abs(second_join_coords[0] - first_join_coords[0]) < 50 and abs(second_join_coords[1] - first_join_coords[1]) < 50:
                        logger.warning(f"Second join button coordinates {second_join_coords} too close to first button {first_join_coords}, using Enter key instead")
                        self.press_key('enter')
                        self.wait(2)
                    else:
                        logger.info(f"OCR found second '加入会议' button at: {second_join_coords}")
                        self.click(second_join_coords[0], second_join_coords[1], "OCR找到的第二个加入会议按钮")
                        self.wait(2)
                else:
                    logger.info("OCR failed to find second '加入会议' button")
            
            # Final fallback: use Enter key or fixed coordinates for second button
            if not second_join_coords:
                logger.info("Using Enter key as fallback for second '加入会议' button")
                self.press_key('enter')
                self.wait(2)
            
            # Wait for meeting to load
            self.wait(3)
            
            return f"成功尝试加入会议，会议号: {meeting_id}"
                
        except Exception as e:
            logger.error(f"Error joining meeting: {e}")
            return f"加入会议时发生错误: {e}"

    def _parse_natural_time(self, time_str: str) -> str:
        """Parse natural language time to datetime format.
        
        Args:
            time_str (str): Natural language time like '明天上午10点', 'tomorrow 10am'
            
        Returns:
            str: Formatted datetime string 'YYYY-MM-DD HH:MM'
        """
        from datetime import datetime, timedelta
        import re
        
        if not time_str:
            return None
            
        # If already in correct format, return as is
        if re.match(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}', time_str):
            return time_str
            
        now = datetime.now()
        target_date = now
        target_hour = 10  # default hour
        target_minute = 0
        
        # Parse date part
        if '明天' in time_str or 'tomorrow' in time_str.lower():
            target_date = now + timedelta(days=1)
        elif '后天' in time_str or 'day after tomorrow' in time_str.lower():
            target_date = now + timedelta(days=2)
        elif '今天' in time_str or 'today' in time_str.lower():
            target_date = now
        
        # Parse time part
        # Extract hour from various formats
        hour_patterns = [
            r'(\d{1,2})点',  # 10点
            r'(\d{1,2})时',  # 10时
            r'(\d{1,2}):\d{2}',  # 10:00
            r'(\d{1,2})am',  # 10am
            r'(\d{1,2})pm',  # 2pm
            r'(\d{1,2}) ?am',  # 10 am
            r'(\d{1,2}) ?pm',  # 2 pm
        ]
        
        for pattern in hour_patterns:
            match = re.search(pattern, time_str, re.IGNORECASE)
            if match:
                hour = int(match.group(1))
                if 'pm' in time_str.lower() and hour != 12:
                    hour += 12
                elif 'am' in time_str.lower() and hour == 12:
                    hour = 0
                target_hour = hour
                break
        
        # Extract minute if present
        minute_match = re.search(r'\d{1,2}:(\d{2})', time_str)
        if minute_match:
            target_minute = int(minute_match.group(1))
        
        # Handle morning/afternoon indicators
        if '上午' in time_str or '早上' in time_str or 'morning' in time_str.lower():
            if target_hour > 12:
                target_hour -= 12
        elif '下午' in time_str or 'afternoon' in time_str.lower():
            if target_hour < 12:
                target_hour += 12
        elif '晚上' in time_str or 'evening' in time_str.lower():
            if target_hour < 12:
                target_hour += 12
        
        # Create the target datetime
        target_datetime = target_date.replace(hour=target_hour, minute=target_minute, second=0, microsecond=0)
        
        return target_datetime.strftime('%Y-%m-%d %H:%M')

    def schedule_meeting(self, 
                           meeting_title: str = None,
                           start_time: str = None,
                           duration_hours: int = 1,
                           copy_meeting_info: bool = False) -> str:
        r"""预定会议 - Schedule a meeting with specified title, time and duration.
        
        主要功能：预定腾讯会议，设置会议标题、开始时间和持续时长。
        Primary function: Schedule Tencent Meeting with title, start time and duration.
        
        完整流程 Complete workflow:
        1. 打开腾讯会议应用 Open WeMeet application
        2. 点击预定会议按钮 Click schedule meeting button  
        3. 填写会议详情 Fill meeting details (title, time, duration)
        4. 点击预定按钮 Click schedule button
        5. 复制会议信息到剪贴板 Copy meeting info to clipboard (if copy_meeting_info is True)
        
        Args:
            meeting_title (str, optional): 会议标题 Meeting title. If None, uses default.
            start_time (str, optional): 会议开始时间 Meeting start time. 支持自然语言如'明天上午10点'
                                       Can be natural language like '明天上午10点' or format 'YYYY-MM-DD HH:MM'. 
                                       If None, uses current time + 5 minutes.
            duration_hours (int): 会议持续时长(小时) Meeting duration in hours. Default is 1.
            copy_meeting_info (bool): 是否复制会议信息 Whether to copy meeting info. Default is False.
        
        Returns:
            str: 成功消息包含会议详情或错误消息 Success message with meeting details or error message.
        """
        try:
            # Step 1: Open WeMeet application
            logger.info("Opening WeMeet application...")
            open_result = self.open_wemeet()
            if "Error" in open_result:
                return f"Failed to open WeMeet: {open_result}"
            
            # Wait for application to fully load completely
            # self.wait(3)
            
            # Try to bring WeMeet window to front and ensure it's focused
            logger.info("Activating WeMeet window...")
            
            # Use Alt+Tab to switch to WeMeet window
            # self.hotkey('alt', 'tab')
            # self.wait(1)
            
            # Try clicking on WeMeet window title or taskbar
            # Use keyboard shortcuts to ensure window is active
            
            # Step 2: Find and click "预定会议" button
            logger.info("Looking for schedule meeting button...")
            
            # Store the coordinates of the first button to avoid clicking the same location
            schedule_meeting_coords = None
            
            # Try vision model first
            schedule_button_texts = ["预定会议"]
            schedule_meeting_coords = self._find_button_with_vision_model(schedule_button_texts)
            if schedule_meeting_coords:
                logger.info(f"Successfully found '预定会议' button using vision model at: {schedule_meeting_coords}")
                self.click(schedule_meeting_coords[0], schedule_meeting_coords[1], "视觉模型找到的预定会议按钮")
                self.wait(1)
            else:
                # Try OCR fallback
                if self.has_ocr:
                    schedule_meeting_coords = self._take_screenshot_and_find_text(schedule_button_texts)
                    if schedule_meeting_coords:
                        logger.info(f"Found '预定会议' button using OCR at: {schedule_meeting_coords}")
                        self.click(schedule_meeting_coords[0], schedule_meeting_coords[1], "OCR找到的预定会议按钮")
                        self.wait(3)
                    else:
                        # Try fixed coordinates as fallback (based on user's log: 305, 415, doubled to 610, 830)
                        logger.info("Trying fixed coordinates for '预定会议' button")
                        schedule_meeting_coords = (610, 830)
                        self.click(610, 830, "默认坐标预定会议按钮")
                        self.wait(3)
                else:
                    # Try fixed coordinates as fallback
                    logger.info("Trying fixed coordinates for '预定会议' button")
                    schedule_meeting_coords = (610, 830)
                    self.click(610, 830, "默认坐标预定会议按钮")
                    self.wait(3)
            
            # Step 3: Fill in meeting details if provided
            logger.info("Filling in meeting details...")
            
            # Fill in meeting title if provided
            if meeting_title:
                logger.info(f"Setting meeting title: {meeting_title}")
                # Try to find and click on meeting title field
                title_field_texts = ["会议主题", "Meeting Title", "主题"]
                title_coords = self._find_button_with_vision_model(title_field_texts)
                if title_coords:
                    self.click(title_coords[0], title_coords[1], "会议主题输入框")
                    self.wait(1)
                    # Input new title directly
                    self.hotkey('ctrl', 'a')
                    self.wait(0.3)
                    self.type_text(meeting_title)
                    self.wait(1)
                    # Press Tab twice to move to next field
                    self.press_key('tab')
                    self.wait(0.3)
                    self.press_key('tab')
                    self.wait(0.5)
                else:
                    # Try using Tab navigation to find title field
                    logger.info("Using Tab navigation to find title field")
                    for _ in range(5):
                        self.press_key('tab')
                        self.wait(0.3)
                    self.type_text(meeting_title)
                    self.wait(1)
                    # Press Tab twice to move to next field
                    self.press_key('tab')
                    self.wait(0.3)
                    self.press_key('tab')
                    self.wait(0.5)
            else:
                # If no meeting title provided, press Tab twice to move to date field
                logger.info("No meeting title provided, moving to date field")
                self.press_key('tab')
                self.wait(0.3)
                self.press_key('tab')
                self.wait(0.5)
            
            # Fill in start time if provided
            if start_time:
                logger.info(f"Setting start time: {start_time}")
                # Parse start_time and set it using double-click method
                try:
                    from datetime import datetime
                    # Parse the time format
                    if isinstance(start_time, str):
                        # Handle different time formats
                        if ' ' in start_time:
                            # Format: "YYYY-MM-DD HH:MM" or "YYYY/MM/DD HH:MM"
                            date_part, time_part = start_time.split(' ', 1)
                            # Parse date part
                            if '-' in date_part:
                                year, month, day = date_part.split('-')
                            elif '/' in date_part:
                                year, month, day = date_part.split('/')
                            else:
                                # Default to current date if parsing fails
                                current_date = datetime.now()
                                year, month, day = str(current_date.year), str(current_date.month), str(current_date.day)
                            
                            # Parse time part
                            if ':' in time_part:
                                hour, minute = time_part.split(':')
                                logger.info(f"Parsed time from '{time_part}': hour={hour}, minute={minute}")
                            else:
                                hour, minute = "10", "00"  # Default time
                                logger.info(f"Using default time: hour={hour}, minute={minute}")
                        else:
                            # Only time provided or other format
                            current_date = datetime.now()
                            year, month, day = str(current_date.year), str(current_date.month), str(current_date.day)
                            if ':' in start_time:
                                hour, minute = start_time.split(':')
                                logger.info(f"Parsed time from start_time '{start_time}': hour={hour}, minute={minute}")
                            else:
                                hour, minute = "10", "00"  # Default time
                                logger.info(f"Using default time: hour={hour}, minute={minute}")
                        
                        # Find the start time area using vision model or OCR
                        time_field_texts = ["开始", "Start Time", "开始时间"]
                        time_area_coords = self._find_button_with_vision_model(time_field_texts)
                        
                        if time_area_coords:
                            # Click on the start time area to focus it
                            base_x, base_y = time_area_coords[0], time_area_coords[1]
                            self.click(base_x, base_y, "开始时间区域")
                            self.wait(1)
                            
                            # Use Tab navigation to move through time fields and set values
                            logger.info(f"Setting date and time: {year}/{month}/{day} {hour}:{minute}")
                            
                            # Method 1: Set date and time separately
                            try:
                                # First input the date in YYYYMMDD format
                                date_str = f"{year}{month.zfill(2)}{day.zfill(2)}"
                                logger.info(f"Typing date string: '{date_str}'")
                                self.type_text(date_str)
                                self.wait(1)
                                
                                # Press Tab twice to move to time field
                                self.press_key('tab')
                                self.wait(0.3)
                                self.press_key('tab')
                                self.wait(0.5)
                                
                                # Then input the time
                                time_str = f"{hour.zfill(2)}:{minute.zfill(2)}"
                                logger.info(f"Typing time string: '{time_str}'")
                                self.type_text(time_str)
                                self.wait(1)
                                
                                # Press Tab twice to move to next field
                                self.press_key('tab')
                                self.wait(0.3)
                                self.press_key('tab')
                                self.wait(0.5)
                                
                                logger.info(f"Set date: {date_str}, time: {time_str}")
                                
                            except Exception as e:
                                logger.warning(f"Method 1 failed, trying Tab navigation: {e}")
                                
                                # Method 2: Use Tab navigation to move through individual fields
                                # First, click on the time area again to ensure focus
                                self.click(base_x, base_y, "重新聚焦时间区域")
                                self.wait(0.5)
                                
                                # Navigate through fields using Tab and set each value
                                time_values = [year, month, day, hour, minute]
                                field_names = ["年份", "月份", "日期", "小时", "分钟"]
                                
                                for i, (value, field_name) in enumerate(zip(time_values, field_names)):
                                    if i > 0:  # Skip first field as we're already focused
                                        self.press_key('tab')
                                        self.wait(0.3)
                                    
                                    # Input value directly
                                    self.type_text(str(value).zfill(2) if field_name != "年份" else str(value))
                                    self.wait(0.3)
                                    
                                    logger.info(f"Set {field_name}: {value}")
                                
                                # Press Tab twice to move to next field after setting all time components
                                self.press_key('tab')
                                self.wait(0.3)
                                self.press_key('tab')
                                self.wait(0.5)
                            
                        else:
                            # Fallback: Try Tab navigation to find time field
                            logger.info("Using Tab navigation to find time field")
                            for _ in range(3):
                                self.press_key('tab')
                                self.wait(0.3)
                            # Try to input the full datetime string
                            self.type_text(start_time)
                            self.wait(1)
                            # Press Tab twice to move to next field
                            self.press_key('tab')
                            self.wait(0.3)
                            self.press_key('tab')
                            self.wait(0.5)
                            
                except Exception as e:
                    logger.warning(f"Failed to set start time: {e}")
            
            # Set duration if provided
            if duration_hours and duration_hours != 1:
                logger.info(f"Setting duration: {duration_hours} hours")
                # Find duration field
                duration_field_texts = ["持续时间", "Duration", "时长"]
                duration_coords = self._find_button_with_vision_model(duration_field_texts)
                if duration_coords:
                    self.click(duration_coords[0], duration_coords[1], "持续时间输入框")
                    self.wait(1)
                    self.type_text(str(duration_hours))
                    self.wait(1)
                else:
                    # Try Tab navigation
                    logger.info("Using Tab navigation to find duration field")
                    for _ in range(2):
                        self.press_key('tab')
                        self.wait(0.3)
                    self.type_text(str(duration_hours))
                    self.wait(1)
            

            # Step 4: Find and click "预定" button (avoid clicking same coordinates as schedule_meeting_coords)
            logger.info("Looking for '预定' button...")
            
            # Try vision model first
            confirm_button_texts = ["预定"]
            confirm_coords = self._find_button_with_vision_model(confirm_button_texts)
            
            # Check for coordinate conflicts with schedule_meeting_coords
            coords_conflict = False
            if confirm_coords and schedule_meeting_coords:
                # Check if coordinates are too close (within 50 pixels)
                x_diff = abs(confirm_coords[0] - schedule_meeting_coords[0])
                y_diff = abs(confirm_coords[1] - schedule_meeting_coords[1])
                if x_diff < 50 and y_diff < 50:
                    coords_conflict = True
                    logger.warning(f"Coordinate conflict detected: confirm_coords={confirm_coords}, schedule_coords={schedule_meeting_coords}")
            
            if confirm_coords and not coords_conflict:
                logger.info(f"Successfully found '预定' button using vision model at: {confirm_coords}")
                self.click(confirm_coords[0], confirm_coords[1], "视觉模型找到的预定按钮")
                self.wait(1)
            else:
                # Try OCR fallback
                if self.has_ocr:
                    confirm_coords = self._take_screenshot_and_find_text(confirm_button_texts)
                    
                    # Check for coordinate conflicts with OCR results
                    coords_conflict = False
                    if confirm_coords and schedule_meeting_coords:
                        x_diff = abs(confirm_coords[0] - schedule_meeting_coords[0])
                        y_diff = abs(confirm_coords[1] - schedule_meeting_coords[1])
                        if x_diff < 50 and y_diff < 50:
                            coords_conflict = True
                            logger.warning(f"OCR coordinate conflict detected: confirm_coords={confirm_coords}, schedule_coords={schedule_meeting_coords}")
                    
                    if confirm_coords and not coords_conflict:
                        logger.info(f"Found '预定' button using OCR at: {confirm_coords}")
                        self.click(confirm_coords[0], confirm_coords[1], "OCR找到的预定按钮")
                        self.wait(3)
                    else:
                        logger.info("OCR failed to find '预定' button or coordinates conflict, trying keyboard shortcut")
                        self.press_key('enter')
                        self.wait(3)
                else:
                    logger.info("No OCR available, trying keyboard shortcut")
                    self.press_key('enter')
                    self.wait(3)
            
            # Step 5: Copy meeting info if requested
            if copy_meeting_info:
                logger.info("Looking for '复制全部信息' button...")
                
                # Try vision model first
                copy_button_texts = ["复制全部信息"]
                if self._click_button_with_vision_model(copy_button_texts):
                    logger.info("Successfully found and clicked '复制全部信息' button using vision model")
                    self.wait(2)
                else:
                    # Try OCR fallback
                    if self.has_ocr:
                        copy_coords = self._take_screenshot_and_find_text(copy_button_texts)
                        if copy_coords:
                            logger.info(f"Found '复制全部信息' button using OCR at: {copy_coords}")
                            self.click(copy_coords[0], copy_coords[1], "OCR找到的复制全部信息按钮")
                            self.wait(2)
                        else:
                            logger.info("OCR failed to find '复制全部信息' button, trying keyboard shortcut")
                            self.hotkey('ctrl', 'c')
                            self.wait(2)
                    else:
                        logger.info("No OCR available, trying keyboard shortcut")
                        self.hotkey('ctrl', 'c')
                        self.wait(2)
                
                # Get meeting information from clipboard
                try:
                    import pyperclip
                    meeting_info = pyperclip.paste()
                    if meeting_info and len(meeting_info.strip()) > 0:
                        logger.info("Successfully copied meeting information")
                        return f"会议预定成功！会议信息：\n{meeting_info}"
                    else:
                        logger.warning("Clipboard is empty or contains no meeting information")
                        return "会议预定成功，但未能获取会议信息"
                except Exception as e:
                    logger.error(f"Failed to get clipboard content: {e}")
                    return "会议预定成功，但未能获取会议信息"
            else:
                logger.info("Meeting scheduled successfully, skipping copy operation")
                return "会议预定成功！"





            
        except Exception as e:
            logger.error(f"Error in schedule_meeting: {e}")
            return f"预定会议时发生错误: {e}"

    def extract_meeting_parameters(self, instruction: str) -> dict:
        r"""从用户指令中提取会议参数。
        
        Args:
            instruction (str): 用户指令
            
        Returns:
            dict: 提取的会议参数
        """
        import re
        from datetime import datetime, timedelta
        
        params = {}
        
        # 提取会议号/会议ID
        meeting_id_patterns = [
            r'会议号为(\d+)',
            r'会议号是(\d+)',
            r'会议号[：:](\d+)',
            r'会议ID为(\d+)',
            r'会议ID是(\d+)',
            r'会议ID[：:](\d+)',
            r'ID为(\d+)',
            r'ID是(\d+)',
            r'ID[：:](\d+)',
            r'号码为(\d+)',
            r'号码是(\d+)',
            r'号码[：:](\d+)',
            r'(\d{9,12})'  # 9-12位数字，通常是会议号格式
        ]
        
        for pattern in meeting_id_patterns:
            match = re.search(pattern, instruction)
            if match:
                params['meeting_id'] = match.group(1).strip()
                break
        
        # 提取会议主题
        title_patterns = [
            r'会议主题为["\']([^"\'\']+)["\']',
            r'主题为["\']([^"\'\']+)["\']',
            r'主题是["\']([^"\'\']+)["\']',
            r'会议主题[：:]([^，。]+)',
            r'主题[：:]([^，。]+)'
        ]
        
        for pattern in title_patterns:
            match = re.search(pattern, instruction)
            if match:
                params['meeting_title'] = match.group(1).strip()
                break
        
        # 提取时间信息
        time_patterns = [
            r'(\d{4})年(\d{1,2})月(\d{1,2})日.*?([上下午晚]).*?(\d{1,2})点(\d{1,2})分',
            r'(\d{4})年(\d{1,2})月(\d{1,2})日.*?(\d{1,2}):(\d{2})',
            r'(\d{4})-(\d{1,2})-(\d{1,2})\s+(\d{1,2}):(\d{2})'
        ]
        
        for pattern in time_patterns:
            match = re.search(pattern, instruction)
            if match:
                if len(match.groups()) == 6:  # 包含上下午的格式
                    year, month, day, period, hour, minute = match.groups()
                    hour = int(hour)
                    if period in ['下午', '晚'] and hour < 12:
                        hour += 12
                    elif period == '上午' and hour == 12:
                        hour = 0
                    params['start_time'] = f"{year}-{month.zfill(2)}-{day.zfill(2)} {hour:02d}:{minute}"
                else:  # 其他格式
                    groups = match.groups()
                    if len(groups) >= 5:
                        year, month, day, hour, minute = groups[:5]
                        params['start_time'] = f"{year}-{month.zfill(2)}-{day.zfill(2)} {hour.zfill(2)}:{minute}"
                break
        
        return params

    def extract_meeting_parameters_regex(self, instruction: str) -> dict:
        """从用户指令中提取会议参数（正则表达式方法）Extract meeting parameters from user instruction using regex.
        
        Args:
            instruction (str): 用户输入的指令文本，包含会议相关信息
            
        Returns:
            dict: 提取的会议参数字典，包含meeting_id、meeting_title、start_time等信息
        """
        import re
        from datetime import datetime, timedelta
        
        params = {}
        
        # 提取会议号/会议ID
        meeting_id_patterns = [
            r'会议号为(\d+)',
            r'会议号是(\d+)',
            r'会议号[：:](\d+)',
            r'会议ID为(\d+)',
            r'会议ID是(\d+)',
            r'会议ID[：:](\d+)',
            r'ID为(\d+)',
            r'ID是(\d+)',
            r'ID[：:](\d+)',
            r'号码为(\d+)',
            r'号码是(\d+)',
            r'号码[：:](\d+)',
            r'(\d{9,12})'  # 9-12位数字，通常是会议号格式
        ]
        
        for pattern in meeting_id_patterns:
            match = re.search(pattern, instruction)
            if match:
                params['meeting_id'] = match.group(1).strip()
                break
        
        # 提取会议主题
        title_patterns = [
            r'会议主题为["\']([^"\'\']+)["\']',
            r'主题为["\']([^"\'\']+)["\']',
            r'主题是["\']([^"\'\']+)["\']',
            r'会议主题[：:]([^，。]+)',
            r'主题[：:]([^，。]+)'
        ]
        
        for pattern in title_patterns:
            match = re.search(pattern, instruction)
            if match:
                params['meeting_title'] = match.group(1).strip()
                break
        
        # 提取时间信息
        time_patterns = [
            r'(\d{4})年(\d{1,2})月(\d{1,2})日.*?([上下午晚]).*?(\d{1,2})点(\d{1,2})分',
            r'(\d{4})年(\d{1,2})月(\d{1,2})日.*?(\d{1,2}):(\d{2})',
            r'(\d{4})-(\d{1,2})-(\d{1,2})\s+(\d{1,2}):(\d{2})'
        ]
        
        for pattern in time_patterns:
            match = re.search(pattern, instruction)
            if match:
                if len(match.groups()) == 6:  # 包含上下午的格式
                    year, month, day, period, hour, minute = match.groups()
                    hour = int(hour)
                    if period in ['下午', '晚'] and hour < 12:
                        hour += 12
                    elif period == '上午' and hour == 12:
                        hour = 0
                    params['start_time'] = f"{year}-{month.zfill(2)}-{day.zfill(2)} {hour:02d}:{minute}"
                else:  # 其他格式
                    groups = match.groups()
                    if len(groups) >= 5:
                        year, month, day, hour, minute = groups[:5]
                        params['start_time'] = f"{year}-{month.zfill(2)}-{day.zfill(2)} {hour.zfill(2)}:{minute}"
                break
        
        return params

    def extract_meeting_parameters_with_llm(self, instruction: str) -> dict:
        """使用LLM从用户指令中提取会议参数 Extract meeting parameters from user instruction using LLM.
        
        Args:
            instruction (str): 用户输入的指令文本，包含会议相关信息
            
        Returns:
            dict: 提取的会议参数字典，包含meeting_id、meeting_title、start_time等信息
        """
        import json
        
        # Initialize a lightweight model for parameter extraction
        model = ModelFactory.create(
            model_platform=ModelPlatformType.QWEN,
            model_type=ModelType.QWEN_TURBO,
            model_config_dict={"temperature": 0.1}
        )
        
        # Create prompt for parameter extraction
        extraction_prompt = f"""你是一个会议参数提取助手。请从用户指令中提取会议相关的参数信息。

需要提取的参数包括：
1. meeting_id: 会议号/会议ID（通常是9-12位数字）
2. meeting_title: 会议主题/标题
3. start_time: 开始时间（格式：YYYY-MM-DD HH:MM）
4. copy_meeting_info: 是否复制会议信息（布尔值，当指令中包含"复制会议信息"、"复制全部信息"、"复制到剪贴板"等关键词时为true）

请分析以下用户指令，提取出所有能识别的参数，以JSON格式返回。如果某个参数无法从指令中提取，则不包含在结果中。

用户指令: {instruction}

提取的参数（JSON格式）:"""
        
        try:
            # 创建字典格式的消息
            message = {
                'role': 'user',
                'content': extraction_prompt
            }
            
            response = model.run([message])
            result_text = response.choices[0].message.content.strip()
            
            # 尝试解析JSON结果
            try:
                # 清理可能的markdown代码块标记
                if result_text.startswith('```json'):
                    result_text = result_text[7:]
                if result_text.endswith('```'):
                    result_text = result_text[:-3]
                result_text = result_text.strip()
                
                params = json.loads(result_text)
                logger.info(f"🔍 LLM提取的参数: {params}")
                return params
                
            except json.JSONDecodeError as e:
                logger.warning(f"⚠️ JSON解析失败，尝试从文本中提取: {e}")
                logger.debug(f"原始响应: {result_text}")
                # 如果JSON解析失败，回退到原始的正则表达式方法
                return self.extract_meeting_parameters(instruction)
                
        except Exception as e:
            logger.warning(f"⚠️ LLM参数提取失败，回退到正则表达式方法: {e}")
            return self.extract_meeting_parameters(instruction)

    def extract_key_operations_with_llm(self, instruction: str) -> str:
        """使用LLM从用户指令中提取关键操作 Extract key operations from user instruction using LLM.
        
        Args:
            instruction (str): 用户输入的指令文本，需要从中提取关键操作
            
        Returns:
            str: 提取的关键操作关键词，用逗号分隔
        """
        
        # Initialize a lightweight model for keyword extraction
        model = ModelFactory.create(
            model_platform=ModelPlatformType.QWEN,
            model_type=ModelType.QWEN_TURBO,
            model_config_dict={"temperature": 0.1}
        )
        
        # Create prompt for keyword extraction
        extraction_prompt = f"""你是一个腾讯会议功能识别助手。腾讯会议主要有以下功能：
1. 预定会议 (schedule_meeting) - 创建新的会议安排
2. 快速会议 (schedule_quick_meeting) - 立即开始会议
3. 加入会议 (join_meeting) - 参加已有会议
4. 复制会议信息 (copy_meeting_info) - 复制会议详情到剪贴板
5. 打开腾讯会议 (open_wemeet) - 启动应用

请分析用户指令，识别需要的功能，返回最匹配的功能关键词。

要求：
1. 提取最核心的动作词汇（如：预定、安排、加入、复制等）
2. 提取重要的对象词汇（如：会议、快速会议、团队会议、详细会议等）
3. 如果有修饰词，保留完整短语（如：快速会议、立即会议、详细会议、团队会议）
4. 返回2-5个最重要的关键词，用逗号分隔
5. 优先提取复合词汇而不是单个词汇
6. 如果指令包含"详细"、"具体"、"完整"等词汇，应提取"详细会议"或"安排会议"
7. 如果指令包含"团队"、"项目"等词汇，应提取"团队会议"或"项目会议"
8. 避免总是返回"预定会议"，要根据具体语境选择更准确的词汇

用户指令: {instruction}

匹配的功能关键词:"""
        
        try:
            # 创建字典格式的消息，而不是BaseMessage对象
            message = {
                'role': 'user',
                'content': extraction_prompt
            }
            
            response = model.run([message])
            keywords = response.choices[0].message.content.strip()
            
            logger.info(f"🔍 LLM提取的关键操作: {keywords}")
            return keywords
            
        except Exception as e:
            logger.warning(f"⚠️ LLM关键词提取失败，使用原始指令: {e}")
            return instruction

    def test_llm_parameter_extraction(self, instruction: str) -> dict:
        """测试LLM参数提取功能 Test LLM parameter extraction functionality.
        
        Args:
            instruction (str): 用于测试的用户指令文本
            
        Returns:
            dict: 测试结果，包含LLM和正则表达式提取的参数对比
        """
        import time
        
        logger.info("=== 🧠 测试LLM参数提取功能 ===")
        logger.info(f"用户指令: {instruction}")
        
        # 测试LLM参数提取
        logger.info("📝 步骤1: 使用LLM提取会议参数...")
        llm_start_time = time.time()
        llm_params = self.extract_meeting_parameters_with_llm(instruction)
        llm_end_time = time.time()
        llm_time = (llm_end_time - llm_start_time) * 1000
        
        # 测试正则表达式参数提取
        logger.info("📝 步骤2: 使用正则表达式提取会议参数...")
        regex_start_time = time.time()
        regex_params = self.extract_meeting_parameters(instruction)
        regex_end_time = time.time()
        regex_time = (regex_end_time - regex_start_time) * 1000
        
        # 合并参数（LLM优先，正则表达式补充）
        logger.info("📝 步骤3: 合并参数结果...")
        final_params = {**regex_params, **llm_params}
        
        # 显示对比结果
        logger.info("📊 参数提取对比结果:")
        logger.info(f"🧠 LLM提取结果: {llm_params}")
        logger.info(f"🔧 正则表达式提取结果: {regex_params}")
        logger.info(f"🎯 最终合并结果: {final_params}")
        
        # 性能统计
        logger.info("📊 性能统计:")
        logger.info(f"⚡ LLM提取时间: {llm_time:.1f}ms")
        logger.info(f"⚡ 正则表达式提取时间: {regex_time:.1f}ms")
        logger.info(f"⚡ 性能比较: LLM比正则表达式{'慢' if llm_time > regex_time else '快'} {abs(llm_time - regex_time):.1f}ms")
        
        return {
            'llm_params': llm_params,
            'regex_params': regex_params,
            'final_params': final_params,
            'llm_time': llm_time,
            'regex_time': regex_time
        }

    def _initialize_fast_tool_selector(self):
        """初始化FastToolSelector Initialize FastToolSelector."""
        try:
            # 获取除execute_with_fast_matching之外的其他工具
            other_tools = [
                FunctionTool(self.open_wemeet),
                FunctionTool(self.schedule_quick_meeting),
                FunctionTool(self.schedule_meeting),
                FunctionTool(self.copy_meeting_info),
                FunctionTool(self.join_meeting),
                FunctionTool(self.extract_meeting_parameters),
                FunctionTool(self.extract_meeting_parameters_with_llm),
                FunctionTool(self.extract_key_operations_with_llm),
                FunctionTool(self.test_llm_parameter_extraction),
            ]
            self.fast_tool_selector = FastToolSelector()
            self.fast_tool_selector.add_tools(other_tools)
            logger.info("FastToolSelector initialized successfully")
        except Exception as e:
            logger.warning(f"Failed to initialize FastToolSelector: {e}")
            self.fast_tool_selector = None
        self._fast_tool_selector_initialized = True

    def test_hybrid_tool_selection(self, instruction: str) -> dict:
        """使用混合方法：LLM提取关键词 + FastToolSelector快速匹配 Hybrid approach: LLM keyword extraction + FastToolSelector.
        
        Args:
            instruction (str): 用户输入的指令文本
            
        Returns:
            dict: 执行结果，包含成功状态和相关信息
        """
        logger.info("=== 🚀 使用混合工具选择器 (LLM + FastToolSelector) ===")
        logger.info(f"用户指令: {instruction}")
        
        try:
            import time
            total_start_time = time.time()
            
            # Step 1: Extract key operations using LLM
            logger.info("📝 步骤1: 使用LLM提取关键操作...")
            llm_start_time = time.time()
            key_operations = self.extract_key_operations_with_llm(instruction)
            llm_end_time = time.time()
            llm_time = (llm_end_time - llm_start_time) * 1000
            
            # Step 2: Initialize FastToolSelector if not already done
            if not self._fast_tool_selector_initialized:
                self._initialize_fast_tool_selector()
            
            if self.fast_tool_selector is None:
                logger.warning("FastToolSelector未初始化，回退到直接执行")
                return {"success": False, "error": "FastToolSelector not available"}
            
            logger.info(f"⚡ 步骤2: FastToolSelector已就绪")
            
            # Step 3: Extract parameters
            logger.info("🔍 步骤3: 提取参数...")
            
            # 使用LLM方法提取参数
            llm_params = self.extract_meeting_parameters_with_llm(instruction)
            logger.info(f"🔍 LLM提取的参数: {llm_params}")
            
            # 对比：使用正则表达式方法
            regex_params = self.extract_meeting_parameters_regex(instruction)
            logger.info(f"🔍 正则表达式提取的参数: {regex_params}")
            
            # 合并参数（LLM优先，正则表达式补充）
            final_params = {**regex_params, **llm_params}
            logger.info(f"🔍 最终合并参数: {final_params}")
            
            fast_start_time = time.time()
            
            # Step 4: Try with extracted keywords first
            logger.info("🎯 步骤4: 使用关键操作进行工具匹配...")
            result = self.fast_tool_selector.execute_tool_directly(key_operations, **final_params)
            
            # If no match with keywords, try with original instruction
            if not result.get('success', False):
                logger.info("🔄 关键词匹配失败，尝试原始指令...")
                result = self.fast_tool_selector.execute_tool_directly(instruction, **final_params)
            
            fast_end_time = time.time()
            fast_time = (fast_end_time - fast_start_time) * 1000
            
            total_end_time = time.time()
            total_time = (total_end_time - total_start_time) * 1000
            
            logger.info(f"📊 性能统计:")
            logger.info(f"⚡ LLM提取时间: {llm_time:.1f}ms")
            logger.info(f"⚡ FastToolSelector时间: {fast_time:.1f}ms")
            logger.info(f"⚡ 总执行时间: {total_time:.1f}ms")
            logger.info(f"🎯 结果: {result}")
            
            return result
            
        except Exception as e:
            logger.error(f"✗ 混合工具选择失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return {"success": False, "error": str(e)}

    def execute_with_fast_matching(self, instruction: str) -> str:
        r"""使用快速匹配机制执行腾讯会议相关操作。
        Execute WeMeet operations using fast matching mechanism.
        
        这个方法会自动使用FastToolSelector进行快速工具匹配，
        避免使用大模型进行函数匹配，提高执行效率。
        
        Args:
            instruction (str): 用户指令，如"预定明天下午3点的会议"
                             User instruction, e.g., "Schedule a meeting tomorrow at 3 PM"
        
        Returns:
            str: 执行结果 Execution result
        """
        # 延迟初始化FastToolSelector
        if not self._fast_tool_selector_initialized:
            self._initialize_fast_tool_selector()
        
        if not self.fast_tool_selector:
            return "FastToolSelector未初始化，无法使用快速匹配功能。请使用具体的工具方法。"
        
        try:
            # 记录性能统计
            start_time = time.time()
            
            # 使用FastToolSelector选择最佳工具
            selection_result = self.fast_tool_selector.select_best_tool(instruction)
            
            if not selection_result:
                return f"未找到匹配的工具来处理查询: {instruction}"
            
            tool_name, selected_tool, confidence = selection_result
            
            if confidence < 0.3:
                return f"查询匹配度过低 (confidence: {confidence:.2f})，请提供更具体的描述。"
            
            # 执行选中的工具
            logger.info(f"执行工具: {tool_name} (confidence: {confidence:.2f})")
            
            # 根据工具类型执行不同的逻辑
            if tool_name == "open_wemeet":
                result = self.open_wemeet()
            elif tool_name == "schedule_quick_meeting":
                result = self.schedule_quick_meeting()
            elif tool_name == "copy_meeting_info":
                result = self.copy_meeting_info()
            elif tool_name == "join_meeting":
                # 尝试从查询中提取会议ID
                import re
                meeting_id_match = re.search(r'\d{6,}', instruction)
                if meeting_id_match:
                    meeting_id = meeting_id_match.group()
                    result = self.join_meeting(meeting_id)
                else:
                    result = "请提供会议ID以加入会议"
            elif tool_name == "schedule_meeting":
                # 对于复杂的会议安排，返回指导信息
                result = "请使用schedule_meeting方法并提供具体的会议标题、开始时间和持续时间"
            else:
                result = f"未知的工具: {tool_name}"
            
            # 记录性能统计
            end_time = time.time()
            execution_time = end_time - start_time
            logger.info(f"快速匹配执行完成，耗时: {execution_time:.2f}秒，工具: {tool_name}，置信度: {confidence:.2f}")
            
            return result
            
        except Exception as e:
            logger.error(f"执行快速匹配时发生错误: {e}")
            return f"执行快速匹配时发生错误: {e}"

    def get_tools(self) -> List[FunctionTool]:
        r"""Returns a list of FunctionTool objects for WeMeet operations.
        
        Returns:
            List[FunctionTool]: List of WeMeet functions.
        """
        return [
            FunctionTool(self.execute_with_fast_matching),
            FunctionTool(self.open_wemeet),
            FunctionTool(self.schedule_quick_meeting),
            FunctionTool(self.schedule_meeting),
            FunctionTool(self.copy_meeting_info),
            FunctionTool(self.join_meeting),
            FunctionTool(self.extract_meeting_parameters),
            FunctionTool(self.extract_meeting_parameters_with_llm),
            FunctionTool(self.extract_key_operations_with_llm),
            FunctionTool(self.test_llm_parameter_extraction),
        ]