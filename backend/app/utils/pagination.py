"""
分页工具函数
"""
from flask import request
from config import Config


def get_pagination_params():
    """
    从请求参数中获取分页参数

    Returns:
        tuple: (page, page_size)
    """
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', Config.DEFAULT_PAGE_SIZE, type=int)

    # 限制page_size最大值
    if page_size > Config.MAX_PAGE_SIZE:
        page_size = Config.MAX_PAGE_SIZE

    # page最小为1
    if page < 1:
        page = 1

    return page, page_size


def paginate_query(query, page, page_size):
    """
    对查询结果进行分页

    Args:
        query: SQLAlchemy查询对象
        page: 页码
        page_size: 每页记录数

    Returns:
        dict: 包含数据和分页信息的字典
    """
    # 获取总记录数
    total = query.count()

    # 计算总页数
    total_pages = (total + page_size - 1) // page_size

    # 如果请求的页码超过总页数，返回最后一页
    if page > total_pages and total_pages > 0:
        page = total_pages

    # 计算offset
    offset = (page - 1) * page_size

    # 获取当前页数据
    items = query.limit(page_size).offset(offset).all()

    return {
        'items': items,
        'pagination': {
            'page': page,
            'page_size': page_size,
            'total': total,
            'total_pages': total_pages,
            'has_prev': page > 1,
            'has_next': page < total_pages
        }
    }


def make_paginated_response(items, pagination, to_dict_func=None):
    """
    构造分页响应

    Args:
        items: 数据列表
        pagination: 分页信息
        to_dict_func: 可选的to_dict转换函数

    Returns:
        dict: 标准响应格式
    """
    if to_dict_func:
        data = [to_dict_func(item) for item in items]
    else:
        data = [item.to_dict() if hasattr(item, 'to_dict') else item for item in items]

    return {
        'success': True,
        'data': data,
        'pagination': pagination
    }
