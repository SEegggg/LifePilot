# ========= Copyright 2023-2024 @ CAMEL-AI.org. All Rights Reserved. =========
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
# ========= Copyright 2023-2024 @ CAMEL-AI.org. All Rights Reserved. =========

# To run this file, you need to configure the Qwen API key
# You can obtain your API key from Bailian platform: bailian.console.aliyun.com
# Set it as QWEN_API_KEY="your-api-key" in your .env file or add it to your environment variables

import sys
sys.path.append("/Users/wangguanbo/Documents/cPilot/project/cPilot_v1")
from dotenv import load_dotenv
from pilot.models import ModelFactory
from pilot.toolkits import (
    CodeExecutionToolkit,
    ExcelToolkit,
    ImageAnalysisToolkit,
    SearchToolkit,
    VideoAnalysisToolkit,
    BrowserToolkit,
    FileWriteToolkit,
    ArxivToolkit,
)
from pilot.types import ModelPlatformType, ModelType
from pilot.societies import RolePlaying

from pilot.logger import set_log_level
from pilot.utils.arxiv_fast_tool_selector import create_arxiv_fast_tool_selector

import pathlib

base_dir = pathlib.Path(__file__).parent.parent
env_path = base_dir / "owl" / ".env"
load_dotenv(dotenv_path=str(env_path))

set_log_level(level="DEBUG")
def is_arxiv_task(question: str) -> bool:
    """判断是否为arxiv相关任务"""
    arxiv_indicators = [
        'arxiv', '论文', 'paper', 'papers', '搜索', '下载', 'search', 'download',
        '学术', 'academic', '研究', 'research', '发表', 'published', '最新', 'latest'
    ]
    
    question_lower = question.lower()
    return any(indicator in question_lower for indicator in arxiv_indicators)


def handle_arxiv_task_directly(question: str) -> str:
    """直接使用Fast Tool Selector处理arxiv任务"""
    # logger.info("Using Arxiv Fast Tool Selector for direct handling")
    
    # 创建arxiv fast tool selector
    fast_selector = create_arxiv_fast_tool_selector(output_dir="./fast_arxiv_results")
    
    # 直接处理任务
    result = fast_selector.handle_arxiv_task(question)
    
    if result["success"]:
        response = f"""✅ Arxiv任务执行成功！

📊 任务结果:
- 找到论文: {result['papers_found']} 篇
- 下载状态: {result['papers_downloaded']}
- 输出目录: {result['output_directory']}
- 查询词: {result['query']}
"""
        
        if result.get('excel_created'):
            response += f"- Excel文件: {result['excel_created']}\n"
        
        response += "\n📚 论文列表:\n"
        for i, paper in enumerate(result['search_results'][:5], 1):  # 显示前5篇
            response += f"{i}. {paper['title']}\n"
            response += f"   📅 发表时间: {paper['published_date']}\n"
            response += f"   👥 作者: {', '.join(paper['authors'][:3])}{'...' if len(paper['authors']) > 3 else ''}\n"
            response += f"   🔗 ArXiv ID: {paper['entry_id'].split('/')[-1] if paper.get('entry_id') else 'N/A'}\n\n"
        
        if len(result['search_results']) > 5:
            response += f"... 还有 {len(result['search_results']) - 5} 篇论文，详情请查看Excel文件\n"
        
        return response
    else:
        return f"❌ Arxiv任务执行失败: {result.get('error', '未知错误')}"


def construct_society(question: str) -> RolePlaying:
    """
    Construct a society of agents based on the given question.

    Args:
        question (str): The task or question to be addressed by the society.

    Returns:
        RolePlaying: A configured society of agents ready to address the question.
    """

    # Create models for different components
    models = {
        "user": ModelFactory.create(
            model_platform=ModelPlatformType.QWEN,
            model_type=ModelType.QWEN_MAX,
            model_config_dict={"temperature": 0},
        ),
        "assistant": ModelFactory.create(
            model_platform=ModelPlatformType.QWEN,
            model_type=ModelType.QWEN_MAX,
            model_config_dict={"temperature": 0},
        ),
        "browsing": ModelFactory.create(
            model_platform=ModelPlatformType.QWEN,
            model_type=ModelType.QWEN_VL_MAX,
            model_config_dict={"temperature": 0},
        ),
        "planning": ModelFactory.create(
            model_platform=ModelPlatformType.QWEN,
            model_type=ModelType.QWEN_MAX,
            model_config_dict={"temperature": 0},
        ),
        "video": ModelFactory.create(
            model_platform=ModelPlatformType.QWEN,
            model_type=ModelType.QWEN_VL_MAX,
            model_config_dict={"temperature": 0},
        ),
        "image": ModelFactory.create(
            model_platform=ModelPlatformType.QWEN,
            model_type=ModelType.QWEN_VL_MAX,
            model_config_dict={"temperature": 0},
        ),
        "document": ModelFactory.create(
            model_platform=ModelPlatformType.QWEN,
            model_type=ModelType.QWEN_VL_MAX,
            model_config_dict={"temperature": 0},
        ),
    }

    # Configure toolkits
    tools = [
        *BrowserToolkit(
            headless=False,  # Set to True for headless mode (e.g., on remote servers)
            web_agent_model=models["browsing"],
            planning_agent_model=models["planning"],
            output_language="Chinese",
        ).get_tools(),
        *ArxivToolkit().get_tools(),
        # *VideoAnalysisToolkit(model=models["video"]).get_tools(),
        # *CodeExecutionToolkit(sandbox="subprocess", verbose=True).get_tools(),
        # *ImageAnalysisToolkit(model=models["image"]).get_tools(),
        # SearchToolkit().search_duckduckgo,
        # SearchToolkit().search_google,  # Comment this out if you don't have google search
        # SearchToolkit().search_wiki,
        # SearchToolkit().search_baidu,
        *ExcelToolkit().get_tools(),
        *DocumentProcessingToolkit(model=models["document"]).get_tools(),
        *FileWriteToolkit(output_dir="./").get_tools(),
    ]

    # Configure agent roles and parameters
    user_agent_kwargs = {"model": models["user"]}
    assistant_agent_kwargs = {"model": models["assistant"], "tools": tools}

    # Configure task parameters
    task_kwargs = {
        "task_prompt": question,
        "with_task_specify": False,
    }

    # Create and return the society
    society = RolePlaying(
        **task_kwargs,
        user_role_name="user",
        user_agent_kwargs=user_agent_kwargs,
        assistant_role_name="assistant",
        assistant_agent_kwargs=assistant_agent_kwargs,
        output_language="Chinese",
    )

    return society


def main():
    r"""Main function to run the OWL system with an example question."""
    # Example research question
    default_task = "帮我从arxiv里找10篇最新发表的关于gui agent的论文，并帮我下载下来，并给每个论文标题和对应发表时间整理到Excel里面"

    # Override default task if command line argument is provided
    task = sys.argv[1] if len(sys.argv) > 1 else default_task

    if is_arxiv_task(task):
        print("🚀 检测到Arxiv任务，启用Fast Tool Selector直接处理...")
        
        # 尝试直接处理
        try:
            answer = handle_arxiv_task_directly(task)
            print(f"\033[94m直接处理结果: {answer}\033[0m")
            return
        except Exception as e:
            print(f"⚠️  Fast Tool处理失败，转向标准Agent流程: {e}")
    # Construct and run the society
    society = construct_society(task)
    answer, chat_history, token_count = run_society(society)

    # Output the result
    print(f"\033[94mAnswer: {answer}\033[0m")


if __name__ == "__main__":
    main()