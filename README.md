<h1 align="center">
	🦉 cPilot
</h1>

</h4>

<div align="center">

🦉 cPilot 是一个前沿的多智能体协作框架，推动任务自动化的边界，基于 [CAMEL-AI 框架](https://github.com/camel-ai/camel)构建。

我们的愿景是革新 AI 智能体协作解决现实任务的方式。通过利用动态智能体交互，cPilot 能够在各个领域实现更自然、高效和强大的任务自动化。

</div>

![](./assets/cPilot_architecture.png)

<br>


</div>

<!-- # Key Features -->
# 📋 目录

- [🔥 最新消息](#-最新消息)
- [🚀 核心功能](#-核心功能)
- [🛠️ 安装方法](#️-安装方法)
- [🚀 快速开始](#-快速开始)
- [🧰 工具包和功能](#-工具包和功能)
- [🌐 Web界面](#-web界面)
- [📄 许可证](#-许可证)

# 🔥 最新消息

- **[2025.08.06]**: We have completed the implementation of cpilot1.0, featuring cross-app operational capabilities between WeChat and Tencent Meeting.


# 🚀 核心功能

## 已实现的专业工具包

### 📱 微信自动化 (WeChat Toolkit)
- 自动发送消息和文件
- 好友管理和群聊操作  
- 朋友圈互动和内容发布
- 智能聊天机器人集成

### 🎥 腾讯会议自动化 (WeMeet Toolkit) 
- 快速创建和预定会议
- 自动加入会议
- 会议信息管理和分享
- 与微信联动的会议通知

### 📚 学术论文工具 (ArXiv Toolkit)
- 智能论文搜索和筛选
- 批量下载学术文献
- 论文内容提取和分析
- 支持多种搜索条件和格式

# ✨️ 其他核心功能

- **在线搜索**: 支持多种搜索引擎（Google、DuckDuckGo、百度、Wikipedia等）进行实时信息检索
- **多模态处理**: 支持处理网络或本地视频、图像和音频数据
- **浏览器自动化**: 使用Playwright框架模拟浏览器交互，包括滚动、点击、输入、下载、导航等
- **文档解析**: 提取Word、Excel、PDF和PowerPoint文件内容，转换为文本或Markdown格式
- **代码执行**: 编写和执行Python代码
- **模型上下文协议(MCP)**: 标准化AI模型与各种工具和数据源的交互

# 🛠️ 安装方法

## **Prerequisites**

### Install Python
Before installing cPilot, ensure you have Python installed (version 3.10, 3.11, or 3.12 is supported):

> **Note for GAIA Benchmark Users**: When running the GAIA benchmark evaluation, please use the `gaia58.18` branch which includes a customized version of the CAMEL framework in the `cPilot/camel` directory. This version contains enhanced toolkits with improved stability specifically optimized for the GAIA benchmark compared to the standard CAMEL installation.

```bash
# Check if Python is installed
python --version

# If not installed, download and install from https://www.python.org/downloads/
# For macOS users with Homebrew:
brew install python@3.10

# For Ubuntu/Debian:
sudo apt update
sudo apt install python3.10 python3.10-venv python3-pip
```

## **安装方法**

### 推荐安装方式 (Using pip)

```bash
# 克隆项目
git clone https://github.com/camel-ai/cPilot.git

# 进入项目目录
cd cPilot

# 创建虚拟环境
python -m venv .venv

# 激活虚拟环境
# macOS/Linux:
source .venv/bin/activate
# Windows:
.venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt --use-pep517
```

### Docker 安装方式

```bash
# 使用预构建镜像
docker compose up -d

# 进入容器运行
docker compose exec cPilot bash
cd .. && source .venv/bin/activate
python examples/run_qwen_zh.py
```

## **Setup Environment Variables**

cPilot requires various API keys to interact with different services.

### Setting Environment Variables Directly

You can set environment variables directly in your terminal:

- **macOS/Linux (Bash/Zsh)**:
  ```bash
  export OPENAI_API_KEY="your-openai-api-key-here"
  # Add other required API keys as needed
  ```

- **Windows (Command Prompt)**:
  ```batch
  set OPENAI_API_KEY=your-openai-api-key-here
  ```

- **Windows (PowerShell)**:
  ```powershell
  $env:OPENAI_API_KEY = "your-openai-api-key-here"
  ```

> **Note**: Environment variables set directly in the terminal will only persist for the current session.

### Alternative: Using a `.env` File

If you prefer using a `.env` file instead, you can:

1. **Copy and Rename the Template**:
   ```bash
   # For macOS/Linux
   cd cPilot
   cp .env_template .env
   
   # For Windows
   cd cPilot
   copy .env_template .env
   ```

   Alternatively, you can manually create a new file named `.env` in the cPilot directory and copy the contents from `.env_template`.

2. **Configure Your API Keys**:
   Open the `.env` file in your preferred text editor and insert your API keys in the corresponding fields.

> **Note**: For the minimal example (`examples/run_mini.py`), you only need to configure the LLM API key (e.g., `OPENAI_API_KEY`).

### **MCP Desktop Commander Setup**

If using MCP Desktop Commander within Docker, run:

```bash
npx -y @wonderwhy-er/desktop-commander setup --force-file-protocol
```

For more detailed Docker usage instructions, including cross-platform support, optimized configurations, and troubleshooting, please refer to [DOCKER_README.md](.container/DOCKER_README_en.md).

# 🚀 快速开始

## 基本使用

安装完成并设置环境变量后，可以直接开始使用：

```bash
# 运行基础版本
python examples/run_qwen_zh.py

# 使用微信功能
python examples/wechat_demo.py

# 使用腾讯会议功能  
python examples/wemeet_demo.py

# 使用ArXiv学术搜索
python examples/arxiv_demo.py
```

## Running with Different Models

### Model Requirements

- **Tool Calling**: cPilot requires models with robust tool calling capabilities to interact with various toolkits. Models must be able to understand tool descriptions, generate appropriate tool calls, and process tool outputs.

- **Multimodal Understanding**: For tasks involving web interaction, image analysis, or video processing, models with multimodal capabilities are required to interpret visual content and context.

#### Supported Models

For information on configuring AI models, please refer to our [CAMEL models documentation](https://docs.camel-ai.org/key_modules/models.html#supported-model-platforms-in-camel).

> **Note**: For optimal performance, we strongly recommend using OpenAI models (GPT-4 or later versions). Our experiments show that other models may result in significantly lower performance on complex tasks and benchmarks, especially those requiring advanced multi-modal understanding and tool use.

cPilot supports various LLM backends, though capabilities may vary depending on the model's tool calling and multimodal abilities. You can use the following scripts to run with different models:

```bash
# Run with Claude model
python examples/run_claude.py

# Run with Qwen model
python examples/run_qwen_zh.py

# Run with Deepseek model
python examples/run_deepseek_zh.py

# Run with other OpenAI-compatible models
python examples/run_openai_compatible_model.py

# Run with Gemini model
python examples/run_gemini.py

# Run with Azure OpenAI
python examples/run_azure_openai.py

# Run with Ollama
python examples/run_ollama.py
```

For a simpler version that only requires an LLM API key, you can try our minimal example:

```bash
python examples/run_mini.py
```

You can run cPilot agent with your own task by modifying the `examples/run.py` script:

```python
# Define your own task
task = "Task description here."

society = construct_society(question)
answer, chat_history, token_count = run_society(society)

print(f"\033[94mAnswer: {answer}\033[0m")
```

For uploading files, simply provide the file path along with your question:

```python
# Task with a local file (e.g., file path: `tmp/example.docx`)
task = "What is in the given DOCX file? Here is the file path: tmp/example.docx"

society = construct_society(question)
answer, chat_history, token_count = run_society(society)
print(f"\033[94mAnswer: {answer}\033[0m")
```

cPilot will then automatically invoke document-related tools to process the file and extract the answer.


### 使用示例

以下是一些可以尝试的任务：

#### 微信自动化示例
- "给张三发送一条消息：明天开会记得带资料"
- "在工作群里分享今天的会议纪要"
- "自动回复所有未读消息"

#### 腾讯会议示例  
- "预定明天下午3点的项目讨论会议"
- "加入会议号123456789的会议"
- "创建一个快速会议并分享链接"

#### ArXiv学术搜索示例
- "搜索5篇关于深度学习的最新论文"
- "下载所有关于GUI Agent的研究论文"
- "查找transformer架构的相关文献"

#### 综合应用示例
- "搜索机器学习论文，然后在微信群里分享链接，并预定讨论会议"

# 🧰 工具包和功能

## Model Context Protocol (MCP)

cPilot's MCP integration provides a standardized way for AI models to interact with various tools and data sources:

Before using MCP, you need to install Node.js first.
### **Install Node.js**
### Windows

Download the official installer: [Node.js](https://nodejs.org/en).

Check "Add to PATH" option during installation.

### Linux
```bash
sudo apt update
sudo apt install nodejs npm -y
```
### Mac
```bash
brew install node
```

### **Install Playwright MCP Service**
```bash
npm install -g @executeautomation/playwright-mcp-server
npx playwright install-deps
```

Try our comprehensive MCP examples:
- `examples/run_mcp.py` - Basic MCP functionality demonstration (local call, requires dependencies)
- `examples/run_mcp_sse.py` - Example using the SSE protocol (Use remote services, no dependencies)

## Available Toolkits

> **Important**: Effective use of toolkits requires models with strong tool calling capabilities. For multimodal toolkits (Web, Image, Video), models must also have multimodal understanding abilities.

cPilot supports various toolkits that can be customized by modifying the `tools` list in your script:

```python
# Configure toolkits
tools = [
    *BrowserToolkit(headless=False).get_tools(),  # Browser automation
    *VideoAnalysisToolkit(model=models["video"]).get_tools(),
    *AudioAnalysisToolkit().get_tools(),  # Requires OpenAI Key
    *CodeExecutionToolkit(sandbox="subprocess").get_tools(),
    *ImageAnalysisToolkit(model=models["image"]).get_tools(),
    SearchToolkit().search_duckduckgo,
    SearchToolkit().search_google,  # Comment out if unavailable
    SearchToolkit().search_wiki,
    SearchToolkit().search_bocha,
    SearchToolkit().search_baidu,
    *ExcelToolkit().get_tools(),
    *DocumentProcessingToolkit(model=models["document"]).get_tools(),
    *FileWriteToolkit(output_dir="./").get_tools(),
]
```

## 主要工具包

### 🔥 重点实现的工具包

#### 📱 WeChat Toolkit (微信工具包)
```python
from pilot.toolkits import WeChatToolkit

wechat = WeChatToolkit()
# 发送消息、管理好友、群聊操作等
```

#### 🎥 WeMeet Toolkit (腾讯会议工具包)  
```python
from pilot.toolkits import WeMeetToolkit

wemeet = WeMeetToolkit()
# 预定会议、加入会议、会议管理等
```

#### 📚 ArXiv Toolkit (学术论文工具包)
```python
from pilot.toolkits import ArxivToolkit

arxiv = ArxivToolkit()
# 搜索论文、下载文献、内容分析等
```

### 其他可用工具包
- **BrowserToolkit**: 浏览器自动化
- **SearchToolkit**: 网络搜索 (Google, DuckDuckGo, Wikipedia)
- **CodeExecutionToolkit**: Python代码执行
- **DocumentProcessingToolkit**: 文档解析 (PDF, DOCX等)

## 自定义配置

配置您需要的工具包：

```python
# 导入工具包
from pilot.toolkits import WeChatToolkit, WeMeetToolkit, ArxivToolkit

# 配置工具列表
tools = [
    *WeChatToolkit().get_tools(),        # 微信功能
    *WeMeetToolkit().get_tools(),        # 腾讯会议功能  
    *ArxivToolkit().get_tools(),         # 学术搜索功能
]

# 传递给助手代理
assistant_agent_kwargs = {"model": models["assistant"], "tools": tools}
```

# 🌐 Web 界面

## 启动Web界面

```bash
# 启动中文版本
python cPilot/webapp_zh.py
```

## 主要功能

- **模型选择**: 支持多种模型 (OpenAI, Qwen, DeepSeek等)
- **环境变量管理**: 直接在界面中配置API密钥
- **交互式聊天**: 通过友好界面与cPilot代理交流
- **任务历史**: 查看交互历史和结果

Web界面基于Gradio构建，在本地运行，数据安全可靠。


# ⏱️ Future Plans

We're continuously working to improve cPilot. Here's what's on our roadmap:

- [x] Write a technical blog post detailing our exploration and insights in multi-agent collaboration in real-world tasks
- [x] Enhance the toolkit ecosystem with more specialized tools for domain-specific tasks
- [x] Develop more sophisticated agent interaction patterns and communication protocols
- [x] Improve performance on complex multi-step reasoning tasks

# 📄 License

The source code is licensed under Apache 2.0.


# ❓ FAQ

## General Questions

**Q: Why don't I see Chrome running locally after starting the example script?**

A: If cPilot determines that a task can be completed using non-browser tools (such as search or code execution), the browser will not be launched. The browser window will only appear when cPilot determines that browser-based interaction is necessary.

**Q: Which Python version should I use?**

A: cPilot supports Python 3.10, 3.11, and 3.12. 

**Q: How can I contribute to the project?**

A: See our [Contributing](#-contributing) section for details on how to get involved. We welcome contributions of all kinds, from code improvements to documentation updates.

## Experiment Questions

**Q: Which CAMEL version should I use for replicate the role playing result?**

A: We provide a modified version of CAMEL (cPilot/camel) in the gaia58.18 branch. Please make sure you use this CAMEL version for your experiments.

**Q: Why are my experiment results lower than the reported numbers?**

A: Since the GAIA benchmark evaluates LLM agents in a realistic world, it introduces a significant amount of randomness. Based on user feedback, one of the most common issues for replication is, for example, agents being blocked on certain webpages due to network reasons.
We have uploaded a keywords matching script to help quickly filter out these errors [here](https://github.com/camel-ai/cPilot/blob/gaia58.18/cPilot/filter_failed_cases.py).
You can also check this [technical report](https://hypnotic-mind-6bd.notion.site/cPilot-Optimized-Workforce-Learning-for-General-Multi-Agent-Assistance-in-Real-World-Task-Automation-1d4004aeb21380158749c7f84b20643f?pvs=74) for more details when evaluating LLM agents in realistic open-world environments.



