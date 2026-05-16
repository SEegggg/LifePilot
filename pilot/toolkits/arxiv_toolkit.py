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

from typing import Dict, Generator, List, Optional, Any
import re
import pandas as pd
from pathlib import Path
import time

from pilot.logger import get_logger
from pilot.toolkits.base import BaseToolkit
from pilot.toolkits.function_tool import FunctionTool
from pilot.utils import MCPServer, dependencies_required
from pilot.utils.fast_tool_selector import FastToolSelector

logger = get_logger(__name__)


class ArxivSpecificFastToolSelector(FastToolSelector):
    r"""Arxiv-specific fast tool selector with enhanced scoring."""
    
    def __init__(self, similarity_threshold: float = 0.2):
        super().__init__(similarity_threshold=similarity_threshold)
        self._setup_arxiv_keywords()
    
    def _setup_arxiv_keywords(self):
        r"""Setup arxiv-specific keyword mappings."""
        arxiv_keywords = {
            # Chinese keywords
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
            
            # English keywords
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
            
            # Compound phrases
            '搜索论文': ['search_papers', 'search', 'papers', 'arxiv'],
            '下载论文': ['download_papers', 'download', 'papers', 'arxiv'],
            '最新论文': ['latest_papers', 'recent_papers', 'search', 'latest'],
            'gui agent': ['gui', 'agent', 'graphical', 'interface'],
            '图形界面智能体': ['gui', 'agent', 'interface', 'graphical'],
            '用户界面代理': ['gui', 'agent', 'interface', 'user']
        }
        
        # Merge with existing keyword mappings
        self.keyword_mappings.update(arxiv_keywords)
    
    def _calculate_similarity_score(self, instruction: str, tool: FunctionTool) -> float:
        r"""Calculate arxiv-specific similarity score."""
        base_score = super()._calculate_similarity_score(instruction, tool)
        
        tool_name = tool.get_function_name().lower()
        instruction_lower = instruction.lower()
        
        # Arxiv-specific boost scoring
        arxiv_boost = 0.0
        
        # Core arxiv boost
        if 'arxiv' in instruction_lower or '论文' in instruction_lower:
            if 'search' in tool_name or 'download' in tool_name:
                arxiv_boost += 0.3
        
        # Search-related boost
        if any(word in instruction_lower for word in ['搜索', '查找', 'search', 'find']):
            if 'search' in tool_name:
                arxiv_boost += 0.4
        
        # Download-related boost  
        if any(word in instruction_lower for word in ['下载', 'download', '获取', 'get']):
            if 'download' in tool_name:
                arxiv_boost += 0.4
        
        # Topic-specific boost
        if any(topic in instruction_lower for topic in ['gui', 'agent', '智能体', '代理', '界面']):
            arxiv_boost += 0.2
        
        # Quantity-related boost (e.g., 10篇)
        if re.search(r'\d+篇|\d+个|\d+ papers?', instruction_lower):
            arxiv_boost += 0.1
            
        # Excel-related boost
        if any(word in instruction_lower for word in ['excel', '表格', '整理', 'organize']):
            arxiv_boost += 0.2
        
        final_score = min(base_score + arxiv_boost, 1.0)
        return final_score


@MCPServer()
class ArxivToolkit(BaseToolkit):
    r"""A toolkit for interacting with the arXiv API to search and download
    academic papers.
    """

    @dependencies_required('arxiv')
    def __init__(self, timeout: Optional[float] = None, output_dir: str = "./arxiv_papers") -> None:
        r"""Initializes the ArxivToolkit and sets up the arXiv client."""
        super().__init__(timeout=timeout)
        import arxiv

        self.client = arxiv.Client()
        self.output_dir = output_dir
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)
        
        # Initialize fast tool selector (delay initialization until first use)
        self.fast_tool_selector = None
        self._fast_tool_selector_initialized = False

    def _print_progress_bar(self, current: int, total: int, description: str = "", width: int = 50):
        r"""打印进度条"""
        if total == 0:
            return
        
        percentage = current / total
        filled_width = int(width * percentage)
        bar = '█' * filled_width + '░' * (width - filled_width)
        
        print(f"\r🔄 {description} [{bar}] {current}/{total} ({percentage:.1%})", end='', flush=True)
        if current == total:
            print()  # 完成时换行

    def _log_paper_info(self, paper_info: Dict, index: int, total: int):
        r"""记录单篇论文的详细信息"""
        print(f"\n📄 论文 {index}/{total}:")
        print(f"   📝 标题: {paper_info['title'][:80]}{'...' if len(paper_info['title']) > 80 else ''}")
        print(f"   👥 作者: {', '.join(paper_info['authors'][:3])}{'...' if len(paper_info['authors']) > 3 else ''}")
        print(f"   📅 发表日期: {paper_info['published_date']}")
        print(f"   🆔 ArXiv ID: {paper_info['entry_id'].split('/')[-1] if paper_info['entry_id'] else 'N/A'}")
        print(f"   🔗 PDF链接: {paper_info['pdf_url']}")

    def _get_search_results(
        self,
        query: str,
        paper_ids: Optional[List[str]] = None,
        max_results: Optional[int] = 5,
    ) -> Generator:
        r"""Retrieves search results from the arXiv API based on the provided
        query and optional paper IDs.

        Args:
            query (str): The search query string used to search for papers on
                arXiv.
            paper_ids (List[str], optional): A list of specific arXiv paper
                IDs to search for. (default: :obj: `None`)
            max_results (int, optional): The maximum number of search results
                to retrieve. (default: :obj: `5`)

        Returns:
            Generator: A generator that yields results from the arXiv search
                query, which includes metadata about each paper matching the
                query.
        """
        import arxiv

        paper_ids = paper_ids or []
        search_query = arxiv.Search(
            query=query,
            id_list=paper_ids,
            max_results=max_results,
        )
        return self.client.results(search_query)

    def search_papers(
        self,
        query: str,
        paper_ids: Optional[List[str]] = None,
        max_results: Optional[int] = 5,
    ) -> List[Dict[str, str]]:
        r"""Searches for academic papers on arXiv using a query string and
        optional paper IDs.

        Args:
            query (str): The search query string.
            paper_ids (List[str], optional): A list of specific arXiv paper
                IDs to search for. (default: :obj: `None`)
            max_results (int, optional): The maximum number of search results
                to return. (default: :obj: `5`)

        Returns:
            List[Dict[str, str]]: A list of dictionaries, each containing
                information about a paper, including title, published date,
                authors, entry ID, summary, and extracted text from the paper.
        """
        from arxiv2text import arxiv_to_text

        print(f"\n🔍 开始搜索论文...")
        print(f"   🎯 查询词: '{query}'")
        print(f"   📊 最大结果数: {max_results}")
        
        search_results = self._get_search_results(
            query, paper_ids, max_results
        )
        papers_data = []

        print(f"\n📥 正在处理搜索结果...")
        
        # 确保max_results不为None
        total_results = max_results or 5
        
        for i, paper in enumerate(search_results, 1):
            print(f"\n📄 处理第 {i} 篇论文...")
            
            paper_info = {
                "title": paper.title,
                "published_date": paper.updated.date().isoformat(),
                "authors": [author.name for author in paper.authors],
                "entry_id": paper.entry_id,
                "summary": paper.summary,
                "pdf_url": paper.pdf_url,
            }

            # 显示论文基本信息
            self._log_paper_info(paper_info, i, total_results)

            # Extract text from the paper
            print(f"   🔄 正在提取PDF文本内容...")
            try:
                start_time = time.time()
                # TODO: Use chunkr instead of atxiv_to_text for better
                # performance and reliability
                text = arxiv_to_text(paper_info["pdf_url"])
                extract_time = time.time() - start_time
                print(f"   ✅ 文本提取成功 (耗时: {extract_time:.2f}秒, 字符数: {len(text)})")
            except Exception as e:
                print(f"   ❌ 文本提取失败: {str(e)}")
                logger.error(
                    "Failed to extract text content from the PDF at "
                    "the specified URL. "
                    f"URL: {paper_info.get('pdf_url', 'Unknown')} | Error: {e}"
                )
                text = ""

            paper_info['paper_text'] = text
            papers_data.append(paper_info)
            
            # 显示进度
            self._print_progress_bar(i, total_results, "搜索进度")

        print(f"\n✅ 搜索完成! 共找到 {len(papers_data)} 篇论文")
        return papers_data

    def download_papers(
        self,
        query: str,
        paper_ids: Optional[List[str]] = None,
        max_results: Optional[int] = 5,
        output_dir: Optional[str] = "./",
    ) -> str:
        r"""Downloads PDFs of academic papers from arXiv based on the provided
        query.

        Args:
            query (str): The search query string.
            paper_ids (List[str], optional): A list of specific arXiv paper
                IDs to download. (default: :obj: `None`)
            max_results (int, optional): The maximum number of search results
                to download. (default: :obj: `5`)
            output_dir (str, optional): The directory to save the downloaded
                PDFs. Defaults to the current directory.

        Returns:
            str: Status message indicating success or failure.
        """
        try:
            print(f"\n📥 开始下载论文...")
            print(f"   🎯 查询词: '{query}'")
            print(f"   📊 最大下载数: {max_results}")
            print(f"   📁 保存目录: {output_dir}")
            
            search_results = self._get_search_results(
                query, paper_ids, max_results
            )

            # 确保max_results不为None
            total_results = max_results or 5
            downloaded_count = 0
            failed_count = 0
            
            for i, paper in enumerate(search_results, 1):
                print(f"\n📄 下载第 {i} 篇论文:")
                print(f"   📝 标题: {paper.title[:60]}{'...' if len(paper.title) > 60 else ''}")
                print(f"   🆔 ArXiv ID: {paper.entry_id.split('/')[-1]}")
                
                try:
                    start_time = time.time()
                    # 清理文件名，移除不安全字符
                    safe_filename = re.sub(r'[<>:"/\\|?*]', '_', paper.title)
                    safe_filename = safe_filename[:100]  # 限制文件名长度
                    
                    print(f"   🔄 正在下载PDF...")
                    paper.download_pdf(
                        dirpath=output_dir, 
                        filename=f"{safe_filename}.pdf"
                    )
                    download_time = time.time() - start_time
                    downloaded_count += 1
                    print(f"   ✅ 下载成功! (耗时: {download_time:.2f}秒)")
                    
                except Exception as e:
                    failed_count += 1
                    print(f"   ❌ 下载失败: {str(e)}")
                    logger.error(f"Failed to download paper {paper.entry_id}: {e}")
                
                # 显示总体进度
                self._print_progress_bar(i, total_results, "下载进度")
                
                # 添加小延迟避免过于频繁的请求
                if i < total_results:
                    time.sleep(0.5)
            
            print(f"\n🎉 下载完成!")
            print(f"   ✅ 成功下载: {downloaded_count} 篇")
            print(f"   ❌ 下载失败: {failed_count} 篇")
            print(f"   📁 文件保存在: {output_dir}")
            
            return f"成功下载 {downloaded_count} 篇论文，失败 {failed_count} 篇"
            
        except Exception as e:
            error_msg = f"下载过程中发生错误: {e}"
            print(f"\n❌ {error_msg}")
            logger.error(f"Error in download_papers: {e}")
            return error_msg

    def search_and_download_papers(self, 
                                 query: str = "gui agent",
                                 max_results: int = 10,
                                 create_excel: bool = True,
                                 excel_filename: str = "arxiv_papers.xlsx") -> str:
        r"""Search for papers and download them with optional Excel summary.
        
        Args:
            query (str): Search query for papers. (default: "gui agent")
            max_results (int): Maximum number of papers to process. (default: 10)
            create_excel (bool): Whether to create Excel summary. (default: True)
            excel_filename (str): Name of Excel file to create. (default: "arxiv_papers.xlsx")
            
        Returns:
            str: Result message with details about the operation.
        """
        try:
            print(f"\n🚀 开始ArXiv论文搜索和下载任务")
            print(f"{'='*60}")
            print(f"🎯 查询词: '{query}'")
            print(f"📊 最大结果数: {max_results}")
            print(f"📊 创建Excel: {'是' if create_excel else '否'}")
            print(f"📁 输出目录: {self.output_dir}")
            print(f"{'='*60}")
            
            logger.info(f"Starting arxiv search and download for query: '{query}' max_results: {max_results}")
            
            # 1. Search papers
            print(f"\n🔍 第一阶段: 搜索论文")
            search_results = self.search_papers(
                query=query, 
                max_results=max_results
            )
            
            if not search_results:
                error_msg = f"未找到关于 '{query}' 的论文"
                print(f"\n❌ {error_msg}")
                return error_msg
            
            print(f"\n✅ 搜索阶段完成! 找到 {len(search_results)} 篇论文")
            
            # 2. Download papers
            print(f"\n📥 第二阶段: 下载论文")
            download_result = self.download_papers(
                query=query,
                max_results=max_results,
                output_dir=self.output_dir
            )
            
            print(f"\n✅ 下载阶段完成!")
            
            # 3. Create Excel summary if requested
            excel_path = None
            if create_excel:
                print(f"\n📊 第三阶段: 创建Excel汇总")
                print(f"   📝 文件名: {excel_filename}")
                excel_path = self._create_excel_summary(search_results, excel_filename)
                if excel_path:
                    print(f"   ✅ Excel文件创建成功: {excel_path}")
                else:
                    print(f"   ❌ Excel文件创建失败")
            
            # 最终结果汇总
            print(f"\n🎉 任务完成!")
            print(f"{'='*60}")
            result_parts = []
            result_parts.append(f"✅ 成功处理 {len(search_results)} 篇论文")
            result_parts.append(f"🎯 查询词: '{query}'")
            result_parts.append(f"📥 下载结果: {download_result}")
            result_parts.append(f"📁 文件保存在: {self.output_dir}")
            
            if excel_path:
                result_parts.append(f"📊 Excel汇总: {excel_path}")
            
            final_result = "\n".join(result_parts)
            print(final_result)
            print(f"{'='*60}")
            
            return final_result
            
        except Exception as e:
            error_msg = f"任务执行失败: {e}"
            print(f"\n❌ {error_msg}")
            logger.error(f"Error in search_and_download_papers: {e}")
            return error_msg
    
    def _create_excel_summary(self, search_results: List[Dict], filename: str) -> str:
        r"""Create Excel summary file with paper information."""
        try:
            print(f"   🔄 正在准备Excel数据...")
            
            # Prepare data for Excel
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
            
            print(f"   📊 准备了 {len(excel_data)} 行数据")
            print(f"   💾 正在保存Excel文件...")
            
            # Create DataFrame and save as Excel
            df = pd.DataFrame(excel_data)
            excel_path = Path(self.output_dir) / filename
            df.to_excel(excel_path, index=False, engine='openpyxl')
            
            print(f"   ✅ Excel文件保存成功")
            logger.info(f"Excel summary created: {excel_path}")
            return str(excel_path)
            
        except Exception as e:
            print(f"   ❌ Excel创建失败: {e}")
            logger.error(f"Error creating Excel summary: {e}")
            return ""
    
    def _initialize_fast_tool_selector(self):
        r"""Initialize FastToolSelector for arxiv toolkit with enhanced features."""
        try:
            # Get tools excluding execute_with_fast_matching to avoid recursion
            other_tools = [
                FunctionTool(self.search_papers),
                FunctionTool(self.download_papers),
                FunctionTool(self.search_and_download_papers),
            ]
            
            # Create custom FastToolSelector with arxiv-specific scoring
            self.fast_tool_selector = ArxivSpecificFastToolSelector(similarity_threshold=0.2)
            self.fast_tool_selector.add_tools(other_tools)
            
            logger.info("FastToolSelector for arxiv initialized successfully")
        except Exception as e:
            logger.warning(f"Failed to initialize FastToolSelector: {e}")
            self.fast_tool_selector = None
        self._fast_tool_selector_initialized = True
    
    def execute_with_fast_matching(self, instruction: str) -> str:
        r"""Execute arxiv operations using fast matching mechanism.
        
        This method automatically uses FastToolSelector for quick tool matching,
        avoiding the need for LLM-based function selection.
        
        Args:
            instruction (str): User instruction, e.g., "搜索关于GUI agent的10篇论文并下载"
        
        Returns:
            str: Execution result
        """
        # Initialize FastToolSelector if not done yet
        if not self._fast_tool_selector_initialized:
            self._initialize_fast_tool_selector()
        
        if not self.fast_tool_selector:
            return "FastToolSelector未初始化，无法使用快速匹配功能。请使用具体的工具方法。"
        
        try:
            # Use enhanced instruction parsing
            result = self._handle_arxiv_task(instruction)
            
            # Return formatted result string
            if result.get('success', False):
                result_parts = []
                result_parts.append(f"✅ 成功处理arxiv任务")
                result_parts.append(f"📋 查询词: '{result['query']}'")
                result_parts.append(f"📄 找到论文: {result['papers_found']}篇")
                result_parts.append(f"💾 下载结果: {result['papers_downloaded']}")
                result_parts.append(f"📁 保存目录: {result['output_directory']}")
                
                if result.get('excel_created'):
                    result_parts.append(f"📊 Excel文件: {result['excel_created']}")
                
                return "\n".join(result_parts)
            else:
                return f"❌ 任务执行失败: {result.get('error', '未知错误')}"
                
        except Exception as e:
            logger.error(f"Error in execute_with_fast_matching: {e}")
            return f"执行快速匹配时发生错误: {e}"
    
    def _handle_arxiv_task(self, instruction: str) -> Dict[str, Any]:
        r"""Handle arxiv-related task with enhanced instruction parsing.
        
        Args:
            instruction (str): User instruction
            
        Returns:
            Dict[str, Any]: Processing result
        """
        # Parse instruction parameters
        query = "gui agent"  # default query
        max_results = 10     # default count
        
        # Extract query from instruction - improved patterns
        query_patterns = [
            r'关于(.+?)的(?:论文|文章|paper)',
            r'about\s+(.+?)\s+(?:papers?|articles?)',
            r'搜索\s*(.+?)\s*(?:论文|文章|的)',
            r'find.*?about\s+(.+?)\s*(?:papers?|$)',
            r'search.*?for\s+(.+?)\s*(?:papers?|$)',
            r'(?:找|找到|获取|下载)\s*\d*\s*篇?\s*(?:最新)?\s*(?:发表的)?\s*关于\s*(.+?)\s*的\s*论文',
            r'从\s*arxiv\s*里?\s*找\s*\d*\s*篇?\s*(?:最新)?\s*(?:发表的)?\s*关于\s*(.+?)\s*的\s*论文',
            r'下载关于(.+?)的\s*\d*\s*篇?\s*论文'
        ]
        
        for pattern in query_patterns:
            query_match = re.search(pattern, instruction, re.IGNORECASE)
            if query_match:
                query = query_match.group(1).strip()
                break
        
        # Extract number from instruction - improved patterns
        num_patterns = [
            r'(\d+)\s*篇',
            r'(\d+)\s*个',
            r'(\d+)\s*papers?',
            r'(\d+)\s*articles?'
        ]
        
        for pattern in num_patterns:
            num_match = re.search(pattern, instruction, re.IGNORECASE)
            if num_match:
                max_results = int(num_match.group(1))
                break
        
        # Check if Excel is needed - enhanced detection
        excel_keywords = ['excel', '表格', '整理', 'organize', '汇总', 'spreadsheet', '标题', '时间']
        create_excel = any(word in instruction.lower() for word in excel_keywords)
        
        # Check if latest/recent papers are requested
        latest_keywords = ['最新', '最近', '新发表', 'latest', 'recent', 'newest']
        sort_by_date = any(word in instruction.lower() for word in latest_keywords)
        
        logger.info(f"Parsed instruction - Query: '{query}', Max results: {max_results}, Create Excel: {create_excel}, Sort by date: {sort_by_date}")
        
        # Execute search and download with enhanced error handling
        try:
            # 1. Search papers with enhanced query
            # For GUI agent queries, use more comprehensive search terms
            if 'gui agent' in query.lower():
                enhanced_query = 'gui agent OR "graphical user interface agent" OR "visual agent" OR "ui agent"'
            elif 'agent' in query.lower():
                enhanced_query = f'({query}) OR "agent" OR "multi-agent"'
            else:
                enhanced_query = query
                
            logger.info(f"Using enhanced query: '{enhanced_query}'")
            
            search_results = self.search_papers(
                query=enhanced_query, 
                max_results=max_results
            )
            
            # Sort by publication date if latest papers are requested
            if sort_by_date and search_results:
                search_results.sort(key=lambda x: x.get('published_date', ''), reverse=True)
                logger.info(f"Sorted {len(search_results)} papers by publication date (newest first)")
            
            if not search_results:
                return {
                    "success": False,
                    "error": f"No papers found for query: {query}",
                    "query": query
                }
            
            logger.info(f"Found {len(search_results)} papers")
            
            # 2. Download papers
            download_result = self.download_papers(
                query=query,
                max_results=max_results,
                output_dir=self.output_dir
            )
            
            logger.info(f"Download result: {download_result}")
            
            # 3. Create Excel file if requested  
            excel_path = None
            if create_excel:
                excel_filename = "arxiv_papers.xlsx"
                excel_path = self._create_excel_summary(search_results, excel_filename)
                logger.info(f"Created Excel summary with {len(search_results)} papers")
            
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
            logger.error(f"Error in _handle_arxiv_task: {e}")
            return {
                "success": False,
                "error": str(e),
                "query": query
            }

    def get_tools(self) -> List[FunctionTool]:
        r"""Returns a list of FunctionTool objects representing the
        functions in the toolkit.

        Returns:
            List[FunctionTool]: A list of FunctionTool objects
                representing the functions in the toolkit.
        """
        return [
            FunctionTool(self.execute_with_fast_matching),
            # FunctionTool(self.search_papers),
            # FunctionTool(self.download_papers),
            FunctionTool(self.search_and_download_papers),
        ]
