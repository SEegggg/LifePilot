import os
import subprocess
import re
import webbrowser
from pilot.toolkits.base import BaseToolkit
from pilot.toolkits.function_tool import FunctionTool

# 需要安装 wxauto: pip install wxauto
try:
    from wxauto import WeChat
    WX_AUTO_AVAILABLE = True
except ImportError:
    WX_AUTO_AVAILABLE = False

class WeChatToolkit(BaseToolkit):
    """
    A toolkit to launch WeChat and interact with contacts on Windows.
    """

    def __init__(self, wechat_path=None, timeout=None):
        super().__init__(timeout=timeout)
        self.wechat_path = wechat_path or r"E:\Weixin\Weixin.exe"

    def launch_wechat(self) -> str:
        """
        Launch WeChat application.
        Returns:
            str: Success or error message.
        """
        try:
            if not os.path.exists(self.wechat_path):
                return f"WeChat not found at {self.wechat_path}"
            subprocess.Popen([self.wechat_path])
            
            return "WeChat launched successfully."
        except Exception as e:
            return f"Failed to launch WeChat: {e}"

    def get_sessions(self) -> str:
        """
        Get all current chat sessions.
        Returns:
            str: List of chat sessions or error message.
        """
        if not WX_AUTO_AVAILABLE:
            return "wxauto is not installed. Please run 'pip install wxauto' first."
        try:
            wx = WeChat()
            sessions = wx.GetSession()
            if sessions:
                # 将SessionElement对象转换为字符串列表
                session_list = [str(session) for session in sessions]
                return f"Current chat sessions: {session_list}"
            else:
                return "No active chat sessions found."
        except Exception as e:
            return f"Failed to get sessions: {e}"

    
    def get_recent_messages(self, contact_name: str, count: int = 1) -> str:
        """
        Get recent messages from a contact.
        Args:
            contact_name (str): The name of the contact.
            count (int): Number of recent messages to retrieve.
        Returns:
            str: Recent messages or error message.
        """
        if not WX_AUTO_AVAILABLE:
            return "wxauto is not installed. Please run 'pip install wxauto' first."
        try:
            wx = WeChat()
            wx.ChatWith(contact_name)
            # 获取最近的消息
            messages = wx.GetAllMessage()
            if messages:
                # 限制返回的消息数量
                recent_messages = messages[-count:] if len(messages) > count else messages
                print(f"Recent messages from '{contact_name}': {recent_messages}")
                # return recent_messages.content
                return messages[-1].content
            else:
                return f"No recent messages found for '{contact_name}'."
        except Exception as e:
            return f"Failed to get recent messages for '{contact_name}': {e}"

    def search_contact(self, search_term: str) -> str:
        """
        Search for contacts by name.
        Args:
            search_term (str): The search term to find contacts.
        Returns:
            str: Search results or error message.
        """
        if not WX_AUTO_AVAILABLE:
            return "wxauto is not installed. Please run 'pip install wxauto' first."
        try:
            wx = WeChat()
            sessions = wx.GetSession()
            if sessions:
                # 处理SessionElement对象，转换为字符串进行比较
                matching_contacts = []
                for session in sessions:
                    # 将SessionElement转换为字符串
                    session_str = str(session)
                    if search_term.lower() in session_str.lower():
                        matching_contacts.append(session_str)
                
                if matching_contacts:
                    return f"Contacts matching '{search_term}': {matching_contacts}"
                else:
                    return f"No contacts found matching '{search_term}'."
            else:
                return "No contacts available for search."
        except Exception as e:
            return f"Failed to search contacts: {e}"
    def send_message(self, contact: str, message: str) -> str:
        """
        Send a message to a WeChat contact.
        Args:
            contact (str): The name of the contact.
            message (str): The message to send.
        Returns:
            str: Success or error message.
        """
        if not WX_AUTO_AVAILABLE:
            return "wxauto is not installed. Please run 'pip install wxauto' first."
        try:
            wx = WeChat()
            wx.GetSession()  # 刷新会话列表
            print(wx.GetSession())
            wx.ChatWith(contact)
            wx.SendMsg(message)
            return f"Message sent to {contact}."
        except Exception as e:
            return f"Failed to send message to {contact}: {e}"
        
    def send_file(self, contact: str, filepath: str) -> str:
        """
        Send a file to a WeChat contact.
        
        Args:
            contact (str): The name of the contact.
            filepath (str): The path to the file to send.
            
        Returns:
            str: Success or error message.
        """
        if not WX_AUTO_AVAILABLE:
            return "wxauto is not installed. Please run 'pip install wxauto' first."
        try:
            # 检查文件是否存在
            if not os.path.exists(filepath):
                return f"File not found: {filepath}"
            
            wx = WeChat()
            wx.GetSession()  # 刷新会话列表
            wx.ChatWith(contact)
            wx.SendFiles(filepath=filepath)
            return f"File sent to {contact}."
        except Exception as e:
            return f"Failed to send file to {contact}: {e}"

    def get_tools(self):
        return [
            FunctionTool(self.launch_wechat),
            FunctionTool(self.get_recent_messages),
            FunctionTool(self.search_contact),
            FunctionTool(self.send_message),
            FunctionTool(self.send_file),
        ]

if __name__ == "__main__":
    
    toolkit = WeChatToolkit()
    toolkit.launch_wechat()
    # wx = WeChat()
    # wx.SendMsg("你好", who="文件传输助手")
    # 测试获取联系人信息
    print(toolkit.get_sessions())
    recent_messages = toolkit.get_recent_messages("文件传输助手")
    print(recent_messages)
    toolkit.send_message("文件传输助手", "你好，我是李四")

    # result = toolkit.find_reimbursement_urls("文件传输助手", max_messages=10)
    
    # print(result)
    # # 测试URL提取和打开功能
    # test_text = "这是一个测试消息，包含链接 https://www.google.com 和 www.baidu.com"
    # urls = toolkit.extract_urls_from_text(test_text)
    # print(f"提取到的URL: {urls}")
    
    # # 测试打开URL
    # if urls:
    #     print(toolkit.open_url(urls[0]))
    
    # toolkit.send_message("文件传输助手", "你好，我是李四")