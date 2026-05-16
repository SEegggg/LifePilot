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

import re
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path
from difflib import SequenceMatcher

from pilot.toolkits import FunctionTool, ArxivToolkit, ExcelToolkit
from pilot.logger import get_logger

logger = get_logger(__name__)


class ArxivFastToolSelector:
    r"""Arxiv文件处理专用快速工具选择器 - Fast tool selector specifically for Arxiv file processing tasks.
    
    该类专门用于arxiv相关文件处理任务，能够快速识别和调用arxiv搜索、下载以及Excel写入工具。
    This class is specifically designed for arxiv-related file processing tasks, quickly identifying 
    and calling arxiv search, download, and Excel writing tools.
    """

    def __init__(self, 
                 arxiv_toolkit: Optional[ArxivToolkit] = None,
                 excel_toolkit: Optional[ExcelToolkit] = None,
                 output_dir: str = "./arxiv_papers",
                 similarity_threshold: float = 0.2):
        r"""初始化Arxiv文件处理专用工具选择器 Initialize Arxiv file processing fast tool selector.
        
        Args:
            arxiv_toolkit (Optional[ArxivToolkit]): Arxiv工具包实例
            excel_toolkit (Optional[ExcelToolkit]): Excel工具包实例
            output_dir (str): 论文下载输出目录
            similarity_threshold (float): 相似度阈值（降低以提高匹配率）
        """
        self.similarity_threshold = similarity_threshold
        self.tools: Dict[str, FunctionTool] = {}
        self.output_dir = output_dir
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)
        
        # 初始化工具包
        if arxiv_toolkit is None:
            self.arxiv_toolkit = ArxivToolkit()
        else:
            self.arxiv_toolkit = arxiv_toolkit
            
        if excel_toolkit is None:
            self.excel_toolkit = ExcelToolkit()
        else:
            self.excel_toolkit = excel_toolkit
        
        # 添加工具到选择器
        self.add_tools(self.arxiv_toolkit.get_tools())
        self.add_tools(self.excel_toolkit.get_tools())
        
        # 定义arxiv专用关键词映射
        self.keyword_mappings = {
            # 中文关键词
            'arxiv': ['搜索', '查找', '下载', '论文', 'search', 'download', 'paper', 'find'],
            '论文': ['arxiv', 'paper', 'article', 'publication', '搜索', '查找', '下载'],
            '搜索': ['search', 'find', 'query', 'lookup', 'arxiv', '论文', '查找'],
            '查找': ['find', 'search', 'query', 'lookup', 'arxiv', '论文', '搜索'],
            '下载': ['download', 'fetch', 'get', 'retrieve', 'arxiv', '论文'],
            '最新': ['latest', 'recent', 'new', 'newest', 'current', '新'],
            '发表': ['published', 'publish', 'publication', 'release'],
            '关于': ['about', 'on', 'regarding', 'concerning'],
            'gui': ['interface', 'user', 'agent', 'graphical'],
            'agent': ['智能体', '代理', 'ai', 'assistant'],
            '智能体': ['agent', 'ai', 'assistant', '代理'],
            '代理': ['agent', 'proxy', 'assistant', '智能体'],
            '整理': ['organize', 'arrange', 'sort', 'compile', 'excel'],
            'excel': ['表格', 'spreadsheet', '整理', 'organize', 'table'],
            '表格': ['excel', 'table', 'spreadsheet', '整理'],
            '标题': ['title', 'name', 'heading'],
            '时间': ['time', 'date', 'published', 'publish'],
            '作者': ['author', 'writer', 'creator'],
            '摘要': ['abstract', 'summary'],
            
            # 英文关键词
            'search': ['搜索', '查找', 'find', 'query', 'lookup', 'arxiv'],
            'download': ['下载', 'fetch', 'get', 'retrieve', 'arxiv'],
            'find': ['查找', '搜索', 'search', 'lookup', 'arxiv'],
            'paper': ['论文', 'article', 'publication', 'arxiv'],
            'papers': ['论文', 'articles', 'publications', 'arxiv'],
            'latest': ['最新', 'recent', 'new', 'newest'],
            'recent': ['最新', 'latest', 'new'],
            'published': ['发表', 'publish', 'publication'],
            'about': ['关于', 'on', 'regarding'],
            'gui': ['interface', 'user', 'graphical'],
            'write': ['写入', '保存', 'excel', '表格'],
            'save': ['保存', '写入', 'excel', '表格'],
            
            # 复合词和短语
            '搜索论文': ['search_papers', 'search', 'papers', 'arxiv'],
            '下载论文': ['download_papers', 'download', 'papers', 'arxiv'],
            '最新论文': ['latest_papers', 'recent_papers', 'search', 'latest'],
            'gui agent': ['gui', 'agent', 'graphical', 'interface'],
            '图形界面智能体': ['gui', 'agent', 'interface', 'graphical'],
            '用户界面代理': ['gui', 'agent', 'interface', 'user'],
            '写入excel': ['write_excel', 'excel', 'save', '表格'],
            '保存表格': ['save_excel', 'excel', 'write', '表格']
        }
        
        logger.info(f"ArxivFastToolSelector initialized with {len(self.tools)} tools")

    def add_tool(self, tool: FunctionTool) -> None:
        r"""添加工具 Add tool.
        
        Args:
            tool (FunctionTool): 工具函数 Tool function
        """
        tool_name = tool.get_function_name()
        self.tools[tool_name] = tool
        logger.debug(f"Added tool: {tool_name}")

    def add_tools(self, tools: List[FunctionTool]) -> None:
        r"""批量添加工具 Add multiple tools.
        
        Args:
            tools (List[FunctionTool]): 工具函数列表 List of tool functions
        """
        for tool in tools:
            self.add_tool(tool)

    def _extract_keywords(self, text: str) -> List[str]:
        r"""从文本中提取关键词 Extract keywords from text.
        
        Args:
            text (str): 输入文本 Input text
            
        Returns:
            List[str]: 提取的关键词列表 List of extracted keywords
        """
        # 转换为小写并移除标点符号
        text = re.sub(r'[^\w\s\u4e00-\u9fff]', ' ', text.lower())
        
        # 分词（简单的空格分割）
        words = text.split()
        
        # 过滤短词和常见停用词
        stop_words = {'的', '了', '在', '是', '我', '你', '他', '她', '它', '们', 
                     'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for'}
        
        keywords = [word for word in words if len(word) > 1 and word not in stop_words]
        
        return keywords

    def _calculate_similarity_score(self, instruction: str, tool: FunctionTool) -> float:
        r"""计算工具的相似度分数 Calculate similarity score for tool.
        
        Args:
            instruction (str): 用户指令 User instruction
            tool (FunctionTool): 工具函数 Tool function
            
        Returns:
            float: 相似度分数 Similarity score
        """
        instruction_keywords = self._extract_keywords(instruction)
        tool_name = tool.get_function_name()
        tool_description = tool.get_function_description() or ""
        
        # 函数名称匹配分数
        name_score = 0.0
        for keyword in instruction_keywords:
            if keyword in tool_name.lower():
                name_score += 1.0  # 提高直接匹配分数
            elif keyword in self.keyword_mappings:
                related_words = self.keyword_mappings[keyword]
                for related_word in related_words:
                    if related_word in tool_name.lower():
                        name_score += 0.8  # 提高相关词匹配分数
                        break
        
        # Arxiv工具特殊加分
        if 'arxiv' in instruction.lower() or '论文' in instruction.lower():
            if 'search' in tool_name.lower() or 'download' in tool_name.lower():
                name_score += 0.5
        
        # Excel工具特殊加分
        if 'excel' in instruction.lower() or '表格' in instruction.lower():
            if 'excel' in tool_name.lower() or 'write' in tool_name.lower():
                name_score += 0.5
        
        # 搜索相关加分
        if any(word in instruction.lower() for word in ['搜索', '查找', 'search', 'find']):
            if 'search' in tool_name.lower():
                name_score += 0.4
        
        # 下载相关加分  
        if any(word in instruction.lower() for word in ['下载', 'download', '获取', 'get']):
            if 'download' in tool_name.lower():
                name_score += 0.4
                
        # Excel相关加分
        if any(word in instruction.lower() for word in ['excel', '表格', '整理', 'organize', '写入', '保存']):
            if 'excel' in tool_name.lower() or 'write' in tool_name.lower():
                name_score += 0.4
        
        # 函数描述匹配分数
        desc_score = 0.0
        for keyword in instruction_keywords:
            if keyword in tool_description.lower():
                desc_score += 0.5
            elif keyword in self.keyword_mappings:
                related_words = self.keyword_mappings[keyword]
                for related_word in related_words:
                    if related_word in tool_description.lower():
                        desc_score += 0.4
                        break
        
        # 字符串相似度
        string_similarity = SequenceMatcher(None, instruction.lower(), tool_name.lower()).ratio()
        
        # 综合分数 - 给函数名匹配更高权重
        total_score = (name_score * 0.6 + desc_score * 0.3 + string_similarity * 0.1)
        
        # 归一化到0-1范围，但保持较高的基础分数
        normalized_score = min(total_score / max(len(instruction_keywords), 1), 1.0)
        
        # 如果有直接的函数名匹配，确保分数足够高
        if name_score > 0:
            normalized_score = max(normalized_score, 0.3)
        
        return normalized_score

    def select_best_tool(self, instruction: str) -> Optional[Tuple[str, FunctionTool, float]]:
        r"""选择最佳工具 Select best tool.
        
        Args:
            instruction (str): 用户指令 User instruction
            
        Returns:
            Optional[Tuple[str, FunctionTool, float]]: (工具名, 工具对象, 匹配分数)
                                                      (tool_name, tool_object, match_score)
        """
        if not self.tools:
            logger.warning("No tools available for selection")
            return None
        
        best_tool_name = None
        best_tool = None
        best_score = 0.0
        
        logger.info(f"Selecting tool for instruction: '{instruction}'")
        
        for tool_name, tool in self.tools.items():
            score = self._calculate_similarity_score(instruction, tool)
            
            if score > best_score and score >= self.similarity_threshold:
                best_score = score
                best_tool_name = tool_name
                best_tool = tool
        
        if best_tool_name:
            logger.info(f"Selected tool: {best_tool_name} (score: {best_score:.3f})")
            return (best_tool_name, best_tool, best_score)
        else:
            logger.warning(f"No tool found above threshold {self.similarity_threshold}")
            return None

    def execute_tool_directly(self, instruction: str, **kwargs) -> Dict[str, Any]:
        r"""直接执行工具 Execute tool directly.
        
        Args:
            instruction (str): 用户指令 User instruction
            **kwargs: 工具参数 Tool parameters
            
        Returns:
            Dict[str, Any]: 执行结果 Execution result
        """
        selection_result = self.select_best_tool(instruction)
        
        if not selection_result:
            # 如果没有找到直接匹配的工具，尝试解析为复合arxiv任务
            return self._execute_composite_arxiv_task(instruction, **kwargs)
        
        tool_name, tool, score = selection_result
        
        try:
            # 根据工具函数签名过滤参数
            import inspect
            if hasattr(tool, 'func'):
                sig = inspect.signature(tool.func)
                filtered_kwargs = {}
                
                for param_name, param_value in kwargs.items():
                    if param_name in sig.parameters:
                        filtered_kwargs[param_name] = param_value
                    # 特殊参数映射
                    elif param_name == 'query' and 'query' in sig.parameters:
                        filtered_kwargs['query'] = param_value
                    elif param_name == 'max_results' and 'max_results' in sig.parameters:
                        filtered_kwargs['max_results'] = param_value
                    elif param_name == 'output_dir' and 'output_dir' in sig.parameters:
                        filtered_kwargs['output_dir'] = param_value
                    elif param_name == 'filepath' and 'filepath' in sig.parameters:
                        filtered_kwargs['filepath'] = param_value
                    elif param_name == 'data' and 'data' in sig.parameters:
                        filtered_kwargs['data'] = param_value
                
                logger.info(f"Filtered parameters for {tool_name}: {filtered_kwargs}")
                result = tool(**filtered_kwargs)
            else:
                # 如果没有func属性，直接传递所有参数
                result = tool(**kwargs)
            
            return {
                "success": True,
                "tool_name": tool_name,
                "match_score": score,
                "result": result,
                "instruction": instruction
            }
            
        except Exception as e:
            logger.error(f"Error executing tool '{tool_name}': {e}")
            return {
                "success": False,
                "error": str(e),
                "tool_name": tool_name,
                "match_score": score,
                "instruction": instruction
            }

    def _execute_composite_arxiv_task(self, instruction: str, **kwargs) -> Dict[str, Any]:
        r"""执行复合arxiv任务 Execute composite arxiv task.
        
        Args:
            instruction (str): 用户指令 User instruction
            **kwargs: 任务参数 Task parameters
            
        Returns:
            Dict[str, Any]: 执行结果 Execution result
        """
        try:
            # 解析指令参数
            params = self._parse_instruction(instruction)
            params.update(kwargs)
            
            logger.info(f"Parsed parameters: {params}")
            
            # 执行搜索
            if params.get('query'):
                search_result = self.arxiv_toolkit.search_papers(
                    query=params['query'],
                    max_results=params.get('max_results', 5)
                )
                
                # 如果需要下载
                if params.get('download', False):
                    download_result = self.arxiv_toolkit.download_papers(
                        query=params['query'],
                        max_results=params.get('max_results', 5),
                        output_dir=params.get('output_dir', self.output_dir)
                    )
                    
                    # 如果需要写入Excel
                    if params.get('write_excel', False):
                        excel_path = self._create_excel_summary(
                            search_result, 
                            params.get('excel_filename', f"arxiv_{params['query'].replace(' ', '_')}.xlsx")
                        )
                        
                        return {
                            "success": True,
                            "tool_name": "composite_arxiv_task",
                            "result": {
                                "search": search_result,
                                "download": download_result,
                                "excel": excel_path
                            },
                            "parameters": params,
                            "instruction": instruction
                        }
                    else:
                        return {
                            "success": True,
                            "tool_name": "search_and_download_papers",
                            "result": {
                                "search": search_result,
                                "download": download_result
                            },
                            "parameters": params,
                            "instruction": instruction
                        }
                else:
                    # 仅搜索
                    return {
                        "success": True,
                        "tool_name": "search_papers",
                        "result": search_result,
                        "parameters": params,
                        "instruction": instruction
                    }
            else:
                return {
                    "success": False,
                    "error": "无法解析查询参数",
                    "instruction": instruction
                }
                
        except Exception as e:
            logger.error(f"Error executing composite arxiv task: {e}")
            return {
                "success": False,
                "error": str(e),
                "instruction": instruction
            }

    def _parse_instruction(self, instruction: str) -> Dict[str, Any]:
        r"""解析指令中的参数 Parse parameters from instruction.
        
        Args:
            instruction (str): 用户指令 User instruction
            
        Returns:
            Dict[str, Any]: 解析出的参数 Parsed parameters
        """
        params = {}
        
        # 提取查询词
        query_patterns = [
            r'关于(.+?)的论文',
            r'搜索(.+?)相关的论文',
            r'查找(.+?)的论文',
            r'search for papers about (.+)',
            r'find papers on (.+)',
            r'look for (.+) papers'
        ]
        
        for pattern in query_patterns:
            match = re.search(pattern, instruction, re.IGNORECASE)
            if match:
                params['query'] = match.group(1).strip()
                break
        
        # 提取数量
        num_match = re.search(r'(\d+)篇|(\d+)个|(\d+)\s*papers?|(\d+)\s*articles?', instruction, re.IGNORECASE)
        if num_match:
            params['max_results'] = int(num_match.group(1) or num_match.group(2) or num_match.group(3) or num_match.group(4))
        
        # 检查是否需要下载
        params['download'] = any(word in instruction.lower() for word in [
            '下载', 'download', '获取', 'get'
        ])
        
        # 检查是否需要写入Excel
        params['write_excel'] = any(word in instruction.lower() for word in [
            'excel', '表格', '整理', '汇总', 'organize', 'spreadsheet', '写入', '保存'
        ])
        
        # 提取Excel文件名
        filename_match = re.search(r'保存为(.+?)\.xlsx|保存到(.+?)\.xlsx|文件名(.+?)\.xlsx', instruction)
        if filename_match:
            params['excel_filename'] = (filename_match.group(1) or filename_match.group(2) or filename_match.group(3)).strip() + ".xlsx"
        
        return params

    def _create_excel_summary(self, search_results: List[Dict], filename: str) -> str:
        r"""创建包含论文信息的Excel摘要文件 Create Excel summary file with paper information.
        
        Args:
            search_results (List[Dict]): 搜索结果 Search results
            filename (str): Excel文件名 Excel filename
            
        Returns:
            str: Excel文件路径 Excel file path
        """
        try:
            # 准备数据
            excel_data = []
            for i, paper in enumerate(search_results, 1):
                excel_data.append({
                    "序号": i,
                    "论文标题": paper.get("title", "N/A"),
                    "发表时间": paper.get("published_date", "N/A"), 
                    "作者": ", ".join(paper.get("authors", [])),
                    "ArXiv ID": paper.get("entry_id", "N/A").split("/")[-1] if paper.get("entry_id") else "N/A",
                    "PDF链接": paper.get("pdf_url", "N/A"),
                    "摘要": paper.get("summary", "N/A")[:200] + "..." if len(paper.get("summary", "")) > 200 else paper.get("summary", "N/A")
                })
            
            # 创建DataFrame并保存为Excel
            df = pd.DataFrame(excel_data)
            excel_path = Path(self.output_dir) / filename
            df.to_excel(excel_path, index=False, engine='openpyxl')
            
            logger.info(f"Excel summary created: {excel_path}")
            return str(excel_path)
            
        except Exception as e:
            logger.error(f"Error creating Excel summary: {e}")
            return ""

    def get_tool_suggestions(self, instruction: str, top_k: int = 3) -> List[Dict[str, Any]]:
        r"""获取工具建议 Get tool suggestions.
        
        Args:
            instruction (str): 用户指令 User instruction
            top_k (int): 返回的工具数量 Number of tools to return
            
        Returns:
            List[Dict[str, Any]]: 工具建议列表 List of tool suggestions
        """
        if not self.tools:
            return []
        
        tool_scores = []
        
        for tool_name, tool in self.tools.items():
            score = self._calculate_similarity_score(instruction, tool)
            if score >= self.similarity_threshold:
                tool_scores.append({
                    "tool_name": tool_name,
                    "tool": tool,
                    "score": score,
                    "description": tool.get_function_description() or "No description"
                })
        
        # 按分数降序排序
        tool_scores.sort(key=lambda x: x["score"], reverse=True)
        
        return tool_scores[:top_k]

    def create_execution_plan(self, instruction: str, **kwargs) -> Dict[str, Any]:
        r"""创建执行计划 Create execution plan.
        
        Args:
            instruction (str): 用户指令 User instruction
            **kwargs: 工具参数 Tool parameters
            
        Returns:
            Dict[str, Any]: 执行计划 Execution plan
        """
        selection_result = self.select_best_tool(instruction)
        
        if not selection_result:
            return {
                "can_execute": False,
                "reason": "No suitable tool found",
                "instruction": instruction,
                "suggestions": self.get_tool_suggestions(instruction)
            }
        
        tool_name, tool, score = selection_result
        
        return {
            "can_execute": True,
            "tool_name": tool_name,
            "match_score": score,
            "tool_description": tool.get_function_description(),
            "parameters": kwargs,
            "instruction": instruction,
            "execution_method": "direct_call"
        }

    def get_available_tools(self) -> List[Dict[str, str]]:
        r"""获取可用工具列表 Get available tools list.
        
        Returns:
            List[Dict[str, str]]: 工具信息列表 List of tool information
        """
        return [
            {
                "name": tool_name,
                "description": tool.get_function_description() or "No description"
            }
            for tool_name, tool in self.tools.items()
        ]


def create_arxiv_fast_tool_selector(output_dir: str = "./arxiv_papers") -> ArxivFastToolSelector:
    r"""创建arxiv快速工具选择器的工厂函数 Factory function to create arxiv fast tool selector.
    
    Args:
        output_dir (str): 输出目录 Output directory
        
    Returns:
        ArxivFastToolSelector: 配置好的选择器实例 Configured selector instance
    """
    return ArxivFastToolSelector(output_dir=output_dir)