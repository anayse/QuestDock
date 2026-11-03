"""Local-time deadlines; empty values mean no deadline."""
from datetime import datetime
FORMAT='%Y-%m-%d %H:%M:%S'
def parse_deadline(value):
    value=value.strip()
    if not value or value=='无':return ''
    return datetime.strptime(value,FORMAT).strftime(FORMAT)
def deadline_text(task,now=None):
    value=task.get('deadline','')
    if not value:return ''
    if task['progress']>=task['target']:return '已完成'
    try:seconds=int((datetime.strptime(value,FORMAT)-(now or datetime.now())).total_seconds())
    except ValueError:return '截止时间格式有误'
    if seconds<0:return '已超时'
    days,rest=divmod(seconds,86400);hours,rest=divmod(rest,3600);minutes,seconds=divmod(rest,60)
    return f'剩余 {days}天 {hours:02}:{minutes:02}:{seconds:02}'
