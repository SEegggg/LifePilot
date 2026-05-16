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

from pilot.toolkits import FunctionTool, ArxivToolkit, ExcelToolkit
from pilot.utils.fast_tool_selector import FastToolSelector
from pilot.logger import get_logger

logger = get_logger(__name__)


class ArxivFastToolSelector(FastToolSelector):
    r"""Arxiv专用快速工具选择器 - Fast tool selector specifically for Arxiv tasks.
    
    该类专门用于arxiv相关任务，能够快速识别和调用arxiv工具，避免其他agent的干扰。
    This class is specifically designed for arxiv-related tasks, quickly identifying 
    and calling arxiv tools while avoiding interference from other agents.
    """
    
    def __init__(self, 
                 arxiv_toolkit: Optional[ArxivToolkit] = None,
                 excel_toolkit: Optional[ExcelToolkit] = None,
                 output_dir: str = "./arxiv_papers",
                 similarity_threshold: float = 0.2):
        r"""初始化Arxiv快速工具选择器 Initialize Arxiv fast tool selector.
        
        Args:
            arxiv_toolkit (Optional[ArxivToolkit]): Arxiv工具包实例
            excel_toolkit (Optional[ExcelToolkit]): Excel工具包实例
            output_dir (str): 论文下载输出目录
            similarity_threshold (float): 相似度阈值（降低以提高匹配率）
        """
        super().__init__(similarity_threshold=similarity_threshold)
        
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
        
        # 定义arxiv专用关键词映射
        self._setup_arxiv_keywords()
        
        logger.info(f"ArxivFastToolSelector initialized with {len(self.tools)} tools")
    
    def _setup_arxiv_keywords(self):
        r"""设置arxiv专用关键词映射"""
        arxiv_keywords = {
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
            
            # 复合词和短语
            '搜索论文': ['search_papers', 'search', 'papers', 'arxiv'],
            '下载论文': ['download_papers', 'download', 'papers', 'arxiv'],
            '最新论文': ['latest_papers', 'recent_papers', 'search', 'latest'],
            'gui agent': ['gui', 'agent', 'graphical', 'interface'],
            '图形界面智能体': ['gui', 'agent', 'interface', 'graphical'],
            '用户界面代理': ['gui', 'agent', 'interface', 'user']
        }
        
        # 合并到主关键词映射中
        self.keyword_mappings.update(arxiv_keywords)
    
    def _calculate_arxiv_specific_score(self, instruction: str, tool: FunctionTool) -> float:
        r"""计算arxiv特定的相似度分数"""
        base_score = super()._calculate_similarity_score(instruction, tool)
        
        tool_name = tool.get_function_name().lower()
        instruction_lower = instruction.lower()
        
        # Arxiv工具特殊加分
        arxiv_boost = 0.0
        if 'arxiv' in instruction_lower or '论文' in instruction_lower:
            if 'search' in tool_name or 'download' in tool_name:
                arxiv_boost += 0.3
        
        # 搜索相关加分
        if any(word in instruction_lower for word in ['搜索', '查找', 'search', 'find']):
            if 'search' in tool_name:
                arxiv_boost += 0.4
        
        # 下载相关加分  
        if any(word in instruction_lower for word in ['下载', 'download', '获取', 'get']):
            if 'download' in tool_name:
                arxiv_boost += 0.4
        
        # 主题相关加分
        if any(topic in instruction_lower for topic in ['gui', 'agent', '智能体', '代理', '界面']):
            arxiv_boost += 0.2
        
        # 数量相关加分（如10篇）
        if re.search(r'\d+篇|\d+个|\d+ papers?', instruction_lower):
            arxiv_boost += 0.1
            
        # Excel相关加分
        if any(word in instruction_lower for word in ['excel', '表格', '整理', 'organize']):
            arxiv_boost += 0.2
        
        final_score = min(base_score + arxiv_boost, 1.0)
        return final_score
    
    def _calculate_similarity_score(self, instruction: str, tool: FunctionTool) -> float:
        r"""重写相似度计算，使用arxiv特定的评分"""
        return self._calculate_arxiv_specific_score(instruction, tool)
    
    def execute_arxiv_search_and_download(self, 
                                        query: str = "gui agent",
                                        max_results: int = 10,
                                        create_excel: bool = True,
                                        excel_filename: str = "arxiv_papers.xlsx") -> Dict[str, Any]:
        r"""执行完整的arxiv搜索、下载和Excel整理流程
        
        Args:
            query (str): 搜索查询词
            max_results (int): 最大结果数量
            create_excel (bool): 是否创建Excel文件
            excel_filename (str): Excel文件名
            
        Returns:
            Dict[str, Any]: 执行结果
        """
        try:
            logger.info(f"Starting arxiv search and download for query: '{query}'")
            
            # 1. 搜索论文
            search_results = self.arxiv_toolkit.search_papers(
                query=query, 
                max_results=max_results
            )
            
            if not search_results:
                return {
                    "success": False,
                    "error": "No papers found",
                    "query": query
                }
            
            logger.info(f"Found {len(search_results)} papers")
            
            # 2. 下载论文
            download_result = self.arxiv_toolkit.download_papers(
                query=query,
                max_results=max_results,
                output_dir=self.output_dir
            )
            
            logger.info(f"Download result: {download_result}")
            
            # 3. 创建Excel文件
            excel_path = None
            if create_excel:
                excel_path = self._create_excel_summary(search_results, excel_filename)
            
            return {
                "success": True,
                "papers_found": len(search_results),
                "papers_downloaded": download_result,
                "excel_created": excel_path,
                "output_directory": self.output_dir,
                "search_results": search_results,
                "query": query
            }
            
        except Exception as e:
            logger.error(f"Error in execute_arxiv_search_and_download: {e}")
            return {
                "success": False,
                "error": str(e),
                "query": query
            }
    
    def _create_excel_summary(self, search_results: List[Dict], filename: str) -> str:
        r"""创建包含论文信息的Excel摘要文件"""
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
    
    def handle_arxiv_task(self, instruction: str) -> Dict[str, Any]:
        r"""处理arxiv相关任务的主入口方法
        
        Args:
            instruction (str): 用户指令
            
        Returns:
            Dict[str, Any]: 处理结果
        """
        # 解析指令中的参数
        query = "gui agent"  # 默认查询
        max_results = 10     # 默认数量
        
        # 从指令中提取查询词
        if "关于" in instruction:
            query_match = re.search(r'关于(.+?)的论文', instruction)
            if query_match:
                query = query_match.group(1).strip()
        elif "about" in instruction.lower():
            query_match = re.search(r'about\s+(.+?)\s+papers?', instruction.lower())
            if query_match:
                query = query_match.group(1).strip()
        
        # 从指令中提取数量
        num_match = re.search(r'(\d+)篇|(\d+)个|(\d+)\s*papers?', instruction)
        if num_match:
            max_results = int(num_match.group(1) or num_match.group(2) or num_match.group(3))
        
        # 检查是否需要Excel整理
        create_excel = any(word in instruction.lower() for word in ['excel', '表格', '整理', 'organize', '汇总'])
        
        logger.info(f"Parsed instruction - Query: '{query}', Max results: {max_results}, Create Excel: {create_excel}")
        
        # 执行搜索和下载
        return self.execute_arxiv_search_and_download(
            query=query,
            max_results=max_results, 
            create_excel=create_excel
        )
    
    def get_arxiv_tools_info(self) -> List[Dict[str, str]]:
        r"""获取arxiv工具信息"""
        return [
            {
                "name": "search_papers",
                "description": "搜索arxiv论文，返回论文详细信息",
                "usage": "搜索关于特定主题的论文"
            },
            {
                "name": "download_papers", 
                "description": "下载arxiv论文PDF文件",
                "usage": "下载搜索到的论文到本地"
            },
            {
                "name": "handle_arxiv_task",
                "description": "处理完整的arxiv任务流程（搜索+下载+Excel整理）",
                "usage": "一站式处理arxiv相关需求"
            }
        ]


def create_arxiv_fast_tool_selector(output_dir: str = "./arxiv_papers") -> ArxivFastToolSelector:
    r"""创建arxiv快速工具选择器的工厂函数
    
    Args:
        output_dir (str): 输出目录
        
    Returns:
        ArxivFastToolSelector: 配置好的选择器实例
    """
    return ArxivFastToolSelector(output_dir=output_dir)