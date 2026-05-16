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
import json
from typing import Dict, List, Optional, Tuple, Any
from difflib import SequenceMatcher

from pilot.toolkits import FunctionTool
from pilot.logger import get_logger

logger = get_logger(__name__)


class FastToolSelector:
    r"""快速工具选择器 - Fast tool selector without LLM.
    
    该类提供无需大模型参与的快速工具选择功能，通过字符串相似度匹配直接选择和调用工具。
    This class provides fast tool selection without LLM involvement, directly selecting 
    and calling tools through string similarity matching.
    

    """
    
    def __init__(self, similarity_threshold: float = 0.3):
        r"""初始化快速工具选择器 Initialize fast tool selector.
        
        Args:
            similarity_threshold (float): 相似度阈值 Similarity threshold
        """
        self.similarity_threshold = similarity_threshold
        self.tools: Dict[str, FunctionTool] = {}
        
        # 预定义关键词映射 Predefined keyword mappings
        self.keyword_mappings = {
            # 会议相关关键词 Meeting-related keywords
            '会议': ['meeting', 'schedule', 'book', 'arrange', '预定', '安排', '创建'],
            '预定': ['schedule', 'book', 'arrange', 'create', '创建', '安排'],
            '安排': ['schedule', 'arrange', 'book', 'plan', '预定', '计划'],
            '创建': ['create', 'schedule', 'new', 'make', '预定', '新建'],
            '加入': ['join', 'enter', 'participate', '参加', '进入', 'meeting'],
            '参加': ['join', 'participate', 'attend', '加入', '出席', 'meeting'],
            '进入': ['join', 'enter', 'participate', '加入', '参加'],
            '复制': ['copy', 'duplicate', 'clone', '拷贝', '克隆'],
            '信息': ['info', 'information', 'details', '详情', '内容'],
            '打开': ['open', 'launch', 'start', '启动', '运行'],
            '快速': ['quick', 'fast', 'instant', '立即', '即时'],
            '立即': ['quick', 'fast', 'instant', '快速', '即时'],
            '即时': ['quick', 'fast', 'instant', '快速', '立即'],
            # 腾讯会议相关关键词 WeMeet-related keywords
            '腾讯会议': ['wemeet', 'open', 'launch', '打开', '启动', 'tencent', 'meeting'],
            'wemeet': ['腾讯会议', 'open', 'launch', '打开', '启动', 'tencent', 'meeting'],
            '腾讯': ['tencent', 'wemeet', '腾讯会议'],
            'tencent': ['腾讯', 'wemeet', '腾讯会议'],
            # 复合词映射 Compound word mappings
            '快速会议': ['quick_meeting', 'schedule_quick_meeting', 'quick', 'instant'],
            '立即会议': ['quick_meeting', 'schedule_quick_meeting', 'instant', 'quick'],
            '即时会议': ['quick_meeting', 'schedule_quick_meeting', 'instant', 'quick'],
            '团队会议': ['team_meeting', 'schedule_meeting', 'team', 'schedule'],
            '项目会议': ['project_meeting', 'schedule_meeting', 'project', 'schedule'],
            '详细会议': ['detailed_meeting', 'schedule_meeting', 'detailed', 'schedule'],
            '预定会议': ['schedule_meeting', 'schedule', 'book', 'arrange'],
            '安排会议': ['schedule_meeting', 'arrange', 'schedule', 'book'],
            '讨论会议': ['discussion_meeting', 'schedule_meeting', 'discussion', 'schedule'],
            
            # 英文关键词 English keywords
            'quick': ['快速', '立即', 'fast', 'instant', '即时'],
            'fast': ['快速', '立即', 'quick', 'instant'],
            'instant': ['立即', '快速', 'quick', 'fast'],
            'meeting': ['会议'],
            'schedule': ['预定', '安排', 'book', 'arrange'],
            'book': ['预定', '安排', 'schedule', 'arrange'],
            'arrange': ['安排', '预定', 'schedule', 'book'],
            'join': ['加入', '参加', 'participate', 'enter', '进入'],
            'enter': ['进入', '加入', 'join', 'participate'],
            'participate': ['参加', '加入', 'join', 'attend'],
            'copy': ['复制', '拷贝', 'duplicate', 'clone'],
            'info': ['信息', '详情', 'information', 'details'],
            'open': ['打开', '启动', 'launch', 'start'],
        }
    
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
        
        # 特殊处理：如果指令包含"加入"且工具名包含"join"，给予额外分数
        if any(word in instruction.lower() for word in ['加入', '参加', '进入']) and 'join' in tool_name.lower():
            name_score += 1.0
        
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
            return {
                "success": False,
                "error": "No suitable tool found",
                "instruction": instruction
            }
        
        tool_name, tool, score = selection_result
        
        try:
            # 根据工具函数签名过滤参数
            import inspect
            if hasattr(tool, 'func'):
                sig = inspect.signature(tool.func)
                filtered_kwargs = {}
                
                for param_name, param_value in kwargs.items():
                    # 将参数名映射到函数参数
                    if param_name == 'meeting_id' and 'meeting_id' in sig.parameters:
                        filtered_kwargs['meeting_id'] = param_value
                    elif param_name == 'start_time' and 'start_time' in sig.parameters:
                        filtered_kwargs['start_time'] = param_value
                    elif param_name == 'duration' and 'duration_hours' in sig.parameters:
                        filtered_kwargs['duration_hours'] = param_value
                    elif param_name == 'meeting_title' and 'meeting_title' in sig.parameters:
                        filtered_kwargs['meeting_title'] = param_value
                    elif param_name in sig.parameters:
                        filtered_kwargs[param_name] = param_value
                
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