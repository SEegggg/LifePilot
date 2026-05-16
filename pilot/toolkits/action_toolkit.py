import time
import subprocess
import platform
from typing import Optional, Tuple, Dict, Any, Union
import logging

from .base import BaseToolkit

# 延迟导入，避免在导入时就检查依赖
try:
    import pyautogui
    import pytesseract
    from PIL import Image
    DEPENDENCIES_AVAILABLE = True
except ImportError as e:
    DEPENDENCIES_AVAILABLE = False
    MISSING_DEPENDENCY = str(e)

logger = logging.getLogger(__name__)


class ActionToolkit(BaseToolkit):
    """
    1. 完整的参数验证
    2. 跨平台兼容性
    3. 详细的错误处理
    4. 安全的坐标处理
    5. 依赖检查
    6. 日志记录
    """
    
    def __init__(self, timeout: Optional[float] = None):
        super().__init__(timeout=timeout)
        
        # 检查依赖
        if not DEPENDENCIES_AVAILABLE:
            raise ImportError(f"Required dependencies not available: {MISSING_DEPENDENCY}")
        
        # 初始化 pyautogui
        self.pyautogui = pyautogui
        self.pyautogui.FAILSAFE = True
        
        # 获取屏幕信息
        try:
            self.screen_width, self.screen_height = self.pyautogui.size()
        except Exception as e:
            logger.error(f"Failed to get screen size: {e}")
            # 使用默认值
            self.screen_width, self.screen_height = 2880, 1800
        
        # 分辨率自适应设置
        # 参考分辨率（AI模型训练时常用的分辨率）
        self.reference_width = 1920
        self.reference_height = 1080        
        # 计算缩放因子
        # self.x_scale_factor = 1.5
        # self.y_scale_factor = 1.35
        self.x_scale_factor = self.screen_width / self.reference_width
        self.y_scale_factor = self.screen_height / self.reference_height
        
        # 安全区域设置
        self.safe_margin = 0.1
        self.safe_min_x = int(self.screen_width * self.safe_margin)
        self.safe_max_x = int(self.screen_width * (1 - self.safe_margin))
        self.safe_min_y = int(self.screen_height * self.safe_margin)
        self.safe_max_y = int(self.screen_height * (1 - self.safe_margin))
        self.screen_center = (self.screen_width // 2, self.screen_height // 2)
        
        # 平台检测
        self.platform = platform.system().lower()
        
        logger.info(f"ActionToolkit initialized on {self.platform} with screen size: {self.screen_width}x{self.screen_height}")
        logger.info(f"Scale factors: x={self.x_scale_factor:.3f}, y={self.y_scale_factor:.3f}")

    def _validate_coordinates(self, x: Union[int, float], y: Union[int, float]) -> Tuple[int, int]:
        """验证并转换坐标为整数"""
        try:
            x_int = int(x)
            y_int = int(y)
            return x_int, y_int
        except (ValueError, TypeError) as e:
            raise ValueError(f"Invalid coordinates: x={x}, y={y}. Must be numbers. Error: {e}")

    def _get_safe_coordinates(self, x: Union[int, float], y: Union[int, float]) -> Tuple[int, int]:
        """获取安全的坐标位置，支持分辨率自适应"""
        x_int, y_int = self._validate_coordinates(x, y)
        
        # 应用分辨率缩放
        # scaled_x = int(x_int * self.x_scale_factor)
        scaled_x = int(x_int )
        # scaled_y = int(y_int * self.y_scale_factor)
        scaled_y = int(y_int )
        
        # 确保坐标在安全区域内
        safe_x = max(self.safe_min_x, min(scaled_x, self.safe_max_x))
        safe_y = max(self.safe_min_y, min(scaled_y, self.safe_max_y))
        
        logger.debug(f"Coordinate conversion: ({x_int}, {y_int}) -> ({scaled_x}, {scaled_y}) -> ({safe_x}, {safe_y})")
        
        return safe_x, safe_y

    def _validate_duration(self, duration: Union[int, float]) -> float:
        """验证持续时间"""
        try:
            duration_float = float(duration)
            if duration_float < 0:
                raise ValueError("Duration must be non-negative")
            return duration_float
        except (ValueError, TypeError) as e:
            raise ValueError(f"Invalid duration: {duration}. Must be a non-negative number. Error: {e}")

    def _validate_text(self, text: str) -> str:
        """验证文本输入"""
        if not isinstance(text, str):
            raise ValueError(f"Text must be a string, got {type(text)}")
        return text

    def _validate_app_name(self, app_name: str) -> str:
        """验证应用程序名称"""
        if not isinstance(app_name, str) or not app_name.strip():
            raise ValueError("App name must be a non-empty string")
        return app_name.strip()

    def _get_platform_specific_hotkey(self, keys: Tuple[str, ...]) -> Tuple[str, ...]:
        """获取平台特定的热键组合"""
        if self.platform == "darwin":  # macOS
            # macOS 使用 'cmd' 而不是 'ctrl'
            return tuple('cmd' if key == 'ctrl' else key for key in keys)
        return keys

    def click(self, x: Union[int, float], y: Union[int, float], target: str = None) -> str:
        """
        点击指定坐标
        
        Args:
            x: X坐标
            y: Y坐标
            target: 目标元素标识（可选）
            
        Returns:
            str: 操作结果消息
        """
        logger.debug(f"Click called with x={x}, y={y}, target={target}")
        
        try:
            safe_x, safe_y = self._get_safe_coordinates(x, y)
            self.pyautogui.click(x=safe_x, y=safe_y, button="left", clicks=1)
            
            message = f"Click action at ({safe_x},{safe_y}) on {target or 'screen'}"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in click: {e}"
            logger.error(error_msg)
            return error_msg

    def double_click(self, x: Union[int, float], y: Union[int, float], target: str = None) -> str:
        """
        双击指定坐标
        
        Args:
            x: X坐标
            y: Y坐标
            target: 目标元素标识（可选）
            
        Returns:
            str: 操作结果消息
        """
        logger.debug(f"Double click called with x={x}, y={y}, target={target}")
        
        try:
            safe_x, safe_y = self._get_safe_coordinates(x, y)
            self.pyautogui.doubleClick(x=safe_x, y=safe_y, button="left")
            
            message = f"Double click action at ({safe_x},{safe_y}) on {target or 'screen'}"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in double_click: {e}"
            logger.error(error_msg)
            return error_msg

    def scroll(self, direction: str, amount: int, target: str = None) -> str:
        """
        滚动操作
        
        Args:
            direction: 滚动方向 ('up', 'down', 'left', 'right')
            amount: 滚动量
            target: 目标元素（可选）
            
        Returns:
            str: 操作结果消息
        """
        logger.debug(f"Scroll called with direction={direction}, amount={amount}, target={target}")
        
        try:
            # 验证参数
            if not isinstance(direction, str):
                raise ValueError("Direction must be a string")
            
            direction = direction.lower()
            if direction not in ['up', 'down', 'left', 'right']:
                return f"Unsupported scroll direction: {direction}. Supported: up, down, left, right"
            
            if not isinstance(amount, int) or amount <= 0:
                raise ValueError("Amount must be a positive integer")
            
            # 计算滚动量
            if direction == 'up':
                scroll_amount = amount
            elif direction == 'down':
                scroll_amount = -amount
            elif direction == 'left':
                scroll_amount = -amount  # 水平滚动
            else:  # right
                scroll_amount = amount   # 水平滚动
            
            # 执行滚动
            x, y = self.screen_center
            self.pyautogui.scroll(scroll_amount, x=x, y=y)
            
            message = f"Scrolled {direction} by {amount} on {target or 'screen'}"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in scroll: {e}"
            logger.error(error_msg)
            return error_msg

    def type(self, text: str, target: str = None) -> str:
        """
        输入文本
        
        Args:
            text: 要输入的文本
            target: 目标元素（可选）
            
        Returns:
            str: 操作结果消息
        """
        logger.debug(f"Type called with text={text}, target={target}")
        
        try:
            text = self._validate_text(text)
            
            # 移动到屏幕中心
            self.pyautogui.moveTo(self.screen_center[0], self.screen_center[1])
            
            # 输入文本
            self.pyautogui.write(text, interval=0.05)
            
            # 按回车键
            self.pyautogui.press('enter')
            
            message = f"Typed '{text}' into {target or 'screen'} and pressed Enter"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in type: {e}"
            logger.error(error_msg)
            return error_msg

    def long_press(self, x: Union[int, float], y: Union[int, float], duration: float, target: str = None) -> str:
        """
        长按操作
        
        Args:
            x: X坐标
            y: Y坐标
            duration: 持续时间（秒）
            target: 目标元素（可选）
            
        Returns:
            str: 操作结果消息
        """
        logger.debug(f"Long press called with x={x}, y={y}, duration={duration}, target={target}")
        
        try:
            safe_x, safe_y = self._get_safe_coordinates(x, y)
            duration_float = self._validate_duration(duration)
            
            # 执行长按
            self.pyautogui.mouseDown(x=safe_x, y=safe_y, button="left")
            time.sleep(duration_float)
            self.pyautogui.mouseUp(x=safe_x, y=safe_y, button="left")
            
            message = f"Long pressed at ({safe_x},{safe_y}) for {duration_float}s on {target or 'screen'}"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in long_press: {e}"
            logger.error(error_msg)
            return error_msg

    def open_app(self, app_name: str) -> str:
        """
        打开应用程序
        
        Args:
            app_name: 应用程序名称
            
        Returns:
            str: 操作结果消息
        """
        logger.debug(f"Open app called with app_name={app_name}")
        
        try:
            app_name = self._validate_app_name(app_name)
            
            # 平台特定的应用程序名称映射
            app_mapping = {
                'firefox': {
                    'linux': 'firefox',
                    'darwin': 'firefox',
                    'windows': 'firefox.exe'
                },
                'chrome': {
                    'linux': 'google-chrome',
                    'darwin': 'google chrome',
                    'windows': 'chrome.exe'
                },
                'edge': {
                    'linux': 'microsoft-edge',
                    'darwin': 'microsoft edge',
                    'windows': 'msedge.exe'
                }
            }
            
            # 获取平台特定的应用名称
            platform_app_name = app_mapping.get(app_name.lower(), {}).get(self.platform, app_name)
            
            # 启动应用程序
            if self.platform == "windows":
                subprocess.Popen([platform_app_name], shell=True)
            else:
                subprocess.Popen([platform_app_name])
            
            message = f"Opened application: {app_name}"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in open_app: {e}"
            logger.error(error_msg)
            return error_msg

    def press_back(self) -> str:
        """
        按返回键
        
        Returns:
            str: 操作结果消息
        """
        logger.debug("Press back called")
        
        try:
            if self.platform == "darwin":  # macOS
                self.pyautogui.hotkey('cmd', '[')
            else:  # Linux/Windows
                self.pyautogui.hotkey('alt', 'left')
            
            message = "Pressed back button"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in press_back: {e}"
            logger.error(error_msg)
            return error_msg

    def press_home(self) -> str:
        """
        按主页键
        
        Returns:
            str: 操作结果消息
        """
        logger.debug("Press home called")
        
        try:
            if self.platform == "darwin":  # macOS
                self.pyautogui.hotkey('cmd', 'shift', 'h')
            else:  # Linux/Windows
                self.pyautogui.hotkey('winleft', 'd')
            
            message = "Pressed home button"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in press_home: {e}"
            logger.error(error_msg)
            return error_msg

    def press_recent(self) -> str:
        """
        按最近应用键
        
        Returns:
            str: 操作结果消息
        """
        logger.debug("Press recent called")
        
        try:
            if self.platform == "darwin":  # macOS
                self.pyautogui.hotkey('cmd', 'tab')
            else:  # Linux/Windows
                self.pyautogui.hotkey('alt', 'tab')
            
            message = "Pressed recent button"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in press_recent: {e}"
            logger.error(error_msg)
            return error_msg

    def enter(self) -> str:
        """
        按回车键
        
        Returns:
            str: 操作结果消息
        """
        logger.debug("Enter called")
        
        try:
            self.pyautogui.press('enter')
            
            message = "Pressed Enter key"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in enter: {e}"
            logger.error(error_msg)
            return error_msg

    def press_key(self, key: str) -> str:
        """
        按指定按键
        
        Args:
            key: 要按的按键名称，支持常见的键盘按键
            
        Returns:
            str: 操作结果消息
        """
        logger.debug(f"Press key called with key={key}")
        
        try:
            # 验证按键参数
            if not isinstance(key, str) or not key.strip():
                raise ValueError("Key must be a non-empty string")
            
            key = key.strip().lower()
            
            # 支持的按键列表
            supported_keys = {
                # 功能键
                'f1', 'f2', 'f3', 'f4', 'f5', 'f6', 'f7', 'f8', 'f9', 'f10', 'f11', 'f12',
                # 导航键
                'home', 'end', 'pageup', 'pagedown', 'up', 'down', 'left', 'right',
                # 编辑键
                'backspace', 'delete', 'insert', 'tab', 'enter', 'escape', 'esc',
                # 修饰键
                'ctrl', 'alt', 'shift', 'cmd', 'command', 'win', 'windows',
                # 数字键
                '0', '1', '2', '3', '4', '5', '6', '7', '8', '9',
                # 字母键
                'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm',
                'n', 'o', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z',
                # 符号键
                'space', 'spacebar', 'comma', 'period', 'semicolon', 'quote', 'apostrophe',
                'bracketleft', 'bracketright', 'backslash', 'slash', 'minus', 'equal',
                # 其他常用键
                'capslock', 'numlock', 'scrolllock', 'printscreen', 'pause', 'break'
            }
            
            # 检查按键是否支持
            if key not in supported_keys:
                return f"Unsupported key: {key}. Supported keys include: {', '.join(sorted(supported_keys))}"
            
            # 执行按键操作
            self.pyautogui.press(key)
            
            message = f"Pressed key: {key}"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in press_key: {e}"
            logger.error(error_msg)
            return error_msg

    def wait(self, seconds: float = 1.0) -> str:
        """
        等待指定时间
        
        Args:
            seconds: 等待秒数
            
        Returns:
            str: 操作结果消息
        """
        logger.debug(f"Wait called for {seconds} seconds")
        
        try:
            duration = self._validate_duration(seconds)
            time.sleep(duration)
            
            message = f"Waited for {duration} seconds"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in wait: {e}"
            logger.error(error_msg)
            return error_msg

    def complete(self) -> str:
        """
        标记任务完成
        
        Returns:
            str: 操作结果消息
        """
        logger.debug("Complete called")
        return "Task marked as complete."

    def get_screen_info(self, region: Optional[Tuple[int, int, int, int]] = None) -> Dict[str, Any]:
        """
        获取屏幕信息（截图 + OCR）
        
        Args:
            region: 截图区域 (left, top, width, height)
            
        Returns:
            dict: 包含截图和OCR文本的字典
        """
        logger.debug(f"Get screen info called with region={region}")
        
        try:
            # 截图
            screenshot = self.pyautogui.screenshot(region=region)
            
            # OCR文本识别
            try:
                ocr_text = pytesseract.image_to_string(screenshot)
            except Exception as ocr_error:
                logger.warning(f"OCR failed: {ocr_error}")
                ocr_text = ""
            
            result = {
                "screenshot": screenshot,
                "ocr_text": ocr_text,
                "region": region,
                "screen_size": (self.screen_width, self.screen_height)
            }
            
            logger.info("Screen info captured successfully")
            return result
            
        except Exception as e:
            error_msg = f"Error in get_screen_info: {e}"
            logger.error(error_msg)
            return {
                "screenshot": None,
                "ocr_text": "",
                "error": error_msg
            }

    def get_current_position(self) -> str:
        """
        获取当前鼠标位置
        
        Returns:
            str: 鼠标位置信息
        """
        logger.debug("Get current position called")
        
        try:
            x, y = self.pyautogui.position()
            
            message = f"Current mouse position: ({x}, {y})"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in get_current_position: {e}"
            logger.error(error_msg)
            return error_msg

    def get_screen_size(self) -> str:
        """
        获取屏幕尺寸
        
        Returns:
            str: 屏幕尺寸信息
        """
        logger.debug("Get screen size called")
        
        try:
            size = self.pyautogui.size()
            
            message = f"Screen size: {size.width}x{size.height}"
            logger.info(message)
            return message
            
        except Exception as e:
            error_msg = f"Error in get_screen_size: {e}"
            logger.error(error_msg)
            return error_msg

    def smart_click(self, target_description: str) -> str:
        """
        智能点击：通过分析屏幕截图找到目标元素并点击
        
        Args:
            target_description: 目标元素的描述，如"右上角的设置按钮"
            
        Returns:
            str: 操作结果消息
        """
        try:
            # 获取屏幕截图
            screenshot = self.pyautogui.screenshot()            
            # screenshot = screenshot.resize((2560, 1600))
            # 保存临时截图
            import tempfile
            import os
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as temp_file:
                screenshot.save(temp_file.name)
                screenshot_path = temp_file.name
            
            try:
                # 使用专门的坐标检测 prompt
                from pilot.toolkits import ImageAnalysisToolkit
                from pilot.models import ModelFactory
                from pilot.types import ModelPlatformType, ModelType
                
                # 创建图像分析工具
                image_model = ModelFactory.create(
                    model_platform=ModelPlatformType.QWEN,
                    model_type=ModelType.QWEN_VL_MAX,
                    model_config_dict={"temperature": 0},
                )
                image_toolkit = ImageAnalysisToolkit(model=image_model)
                
                # 使用专门的坐标检测 prompt
                coordinate_prompt = f"""You are a precise coordinate detector for UI elements. 
Your task is to analyze this screenshot and find the exact coordinates of: {target_description}

IMPORTANT REQUIREMENTS:
1. Analyze the screenshot carefully to locate the requested element
2. Return ONLY the center coordinates in this exact format: (x, y)
3. Ensure coordinates are within screen bounds (0-{self.screen_width}, 0-{self.screen_height})
4. If you cannot find the element, return: "Element not found"
5. Do not include any other text or explanations in your response

Example responses:
- (960, 540) 
- (1800, 100)
- Element not found

Target to find: {target_description}"""
                
                # 分析截图获取坐标
                result = image_toolkit.ask_question_about_image(
                    image_path=screenshot_path,
                    question=f"Where is {target_description}? Please provide exact coordinates.",
                    sys_prompt=coordinate_prompt
                )
                logger.info(f"target_description: {target_description}")
                logger.info(f"Image analysis result: {result}")
                
                # 解析坐标
                import re
                coord_match = re.search(r'\((\d+),\s*(\d+)\)', result)
                if coord_match:
                    x, y = int(coord_match.group(1)), int(coord_match.group(2))
                    # x = int(x * scale_x)
                    # y = int(y * scale_y)
                    # 验证坐标在屏幕范围内
                    if 0 <= x <= self.screen_width and 0 <= y <= self.screen_height:
                        # 执行点击
                        self.pyautogui.click(x=x, y=y, button="left", clicks=1)
                        message = f"Smart click on '{target_description}' at coordinates ({x}, {y})"
                        logger.info(message)
                        return message
                    else:
                        return f"Coordinates ({x}, {y}) are outside screen bounds"
                else:
                    return f"Could not extract valid coordinates from analysis result: {result}"
                    
            finally:
                # 清理临时文件
                try:
                    os.unlink(screenshot_path)
                except:
                    pass
                    
        except Exception as e:
            error_msg = f"Error in smart_click: {e}"
            logger.error(error_msg)
            return error_msg

    def smart_double_click(self, target_description: str) -> str:
        """
        智能双击：通过分析屏幕截图找到目标元素并双击
        
        Args:
            target_description: 目标元素的描述，如"桌面上的文件夹图标"
            
        Returns:
            str: 操作结果消息
        """
        try:
            # 获取屏幕截图
            screenshot = self.pyautogui.screenshot()
            
            # 保存临时截图
            import tempfile
            import os
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as temp_file:
                screenshot.save(temp_file.name)
                screenshot_path = temp_file.name
            
            try:
                # 使用专门的坐标检测 prompt
                from pilot.toolkits import ImageAnalysisToolkit
                from pilot.models import ModelFactory
                from pilot.types import ModelPlatformType, ModelType
                
                # 创建图像分析工具
                image_model = ModelFactory.create(
                    model_platform=ModelPlatformType.QWEN,
                    model_type=ModelType.QWEN_VL_MAX,
                    model_config_dict={"temperature": 0},
                )
                image_toolkit = ImageAnalysisToolkit(model=image_model)
                
                # 使用专门的坐标检测 prompt
                coordinate_prompt = f"""You are a precise coordinate detector for UI elements. 
Your task is to analyze this screenshot and find the exact coordinates of: {target_description}

IMPORTANT REQUIREMENTS:
1. Analyze the screenshot carefully to locate the requested element
2. Return ONLY the center coordinates in this exact format: (x, y)
3. **IMPORTANT**: The current screen resolution is {self.screen_width}x{self.screen_height}. 
   Ensure coordinates are within screen bounds (0-{self.screen_width}, 0-{self.screen_height})
4. If you cannot find the element, return: "Element not found"
5. Do not include any other text or explanations in your response
6. **Coordinate scaling**: If the screenshot appears to be from a different resolution, 
   scale your coordinates proportionally to match the current screen size.

Example responses:
- (960, 540) 
- (1800, 100)
- Element not found

Target to find: {target_description}
Current screen resolution: {self.screen_width}x{self.screen_height}"""
                
                # 分析截图获取坐标
                result = image_toolkit.ask_question_about_image(
                    image_path=screenshot_path,
                    question=f"Where is {target_description}? Please provide exact coordinates.",
                    sys_prompt=coordinate_prompt
                )
                
                logger.info(f"Image analysis result: {result}")
                
                # 解析坐标
                import re
                coord_match = re.search(r'\((\d+),\s*(\d+)\)', result)
                if coord_match:
                    x, y = int(coord_match.group(1)), int(coord_match.group(2))
                    
                    logger.info(f"AI detected coordinates: ({x}, {y}) for '{target_description}'")
                    
                    # 验证坐标在屏幕范围内
                    if 0 <= x <= self.screen_width and 0 <= y <= self.screen_height:
                        # 执行双击
                        self.pyautogui.doubleClick(x=x, y=y, button="left")
                        message = f"Smart double click on '{target_description}' at coordinates ({x}, {y})"
                        logger.info(message)
                        return message
                    else:
                        # 尝试应用分辨率缩放
                        scaled_x = int(x * self.x_scale_factor)
                        scaled_y = int(y * self.y_scale_factor)
                        
                        if 0 <= scaled_x <= self.screen_width and 0 <= scaled_y <= self.screen_height:
                            self.pyautogui.doubleClick(x=scaled_x, y=scaled_y, button="left")
                            message = f"Smart double click on '{target_description}' at scaled coordinates ({scaled_x}, {scaled_y}) from original ({x}, {y})"
                            logger.info(message)
                            return message
                        else:
                            return f"Coordinates ({x}, {y}) and scaled coordinates ({scaled_x}, {scaled_y}) are outside screen bounds"
                else:
                    return f"Could not extract valid coordinates from analysis result: {result}"
                    
            finally:
                # 清理临时文件
                try:
                    os.unlink(screenshot_path)
                except:
                    pass
                    
        except Exception as e:
            error_msg = f"Error in smart_double_click: {e}"
            logger.error(error_msg)
            return error_msg

    def get_tools(self):
        """获取所有工具"""
        return [
            self.click,
            self.double_click,
            self.smart_click,
            self.smart_double_click,
            self.scroll,
            self.type,
            self.long_press,
            self.open_app,
            self.press_back,
            self.press_home,
            self.press_recent,
            self.enter,
            self.press_key,
            self.wait,
            self.complete,
            self.get_screen_info,
            self.get_current_position,
            self.get_screen_size,
        ]

    def get_status(self) -> Dict[str, Any]:
        """获取工具包状态"""
        return {
            'platform': self.platform,
            'screen_size': (self.screen_width, self.screen_height),
            'reference_resolution': (self.reference_width, self.reference_height),
            'scale_factors': {
                'x_scale': self.x_scale_factor,
                'y_scale': self.y_scale_factor
            },
            'safe_margin': self.safe_margin,
            'safe_zone': {
                'min_x': self.safe_min_x,
                'max_x': self.safe_max_x,
                'min_y': self.safe_min_y,
                'max_y': self.safe_max_y
            },
            'dependencies_available': DEPENDENCIES_AVAILABLE
        } 