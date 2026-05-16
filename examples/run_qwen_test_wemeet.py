import sys
import pathlib

# Add cPilot to Python path
base_dir = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(base_dir))

from dotenv import load_dotenv
from pilot.toolkits.wemeet_toolkit import WeMeetToolkit
from pilot.logger import set_log_level

env_path = base_dir / "cPilot" /"cPilot" / ".env"
load_dotenv(dotenv_path=str(env_path))

set_log_level(level="DEBUG")


def hybrid(instruction: str):
    """使用混合方法：LLM提取关键词 + FastToolSelector快速匹配 Hybrid approach: LLM keyword extraction + FastToolSelector."""
    print("\n=== 🚀 使用混合工具选择器 (LLM + FastToolSelector) ===")
    print(f"用户指令: {instruction}")
    
    try:
        # Initialize WeMeet toolkit
        wemeet_toolkit = WeMeetToolkit()
        print("✓ WeMeet Toolkit 初始化成功")
        
        # Use the integrated hybrid tool selection method
        result = wemeet_toolkit.test_hybrid_tool_selection(instruction)
        
        print(f"\n🎯 执行结果: {result}")
        return result
        
    except Exception as e:
        print(f"✗ 混合工具选择失败: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("使用方法: python run_qwen_test.py [指令]")
        print("示例:")
        print('  python run_qwen_test.py "请帮我创建一个快速会议"')
        print('  python run_qwen_test.py "请帮我在电脑上的腾讯会议中预定一个2025年8月10日晚上8点30分名叫12345的会议，并复制会议信息到剪贴板"')
        print('  python run_qwen_test.py "请帮我加入一个会议，会议号为150353723"')
        sys.exit(1)
    
    instruction = sys.argv[1]
    hybrid(instruction)