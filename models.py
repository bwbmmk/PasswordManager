from dataclasses import dataclass, field, asdict
# dataclass是Python中一个方便的装饰器，用于方便地创建数据类。
# 其内部自动有__init__、__repr__、__eq__方法

# 我们可以通过filed方法来避免密码被意外打印
# asdict:可以方便地把类转为一个字典

# https://zhuanlan.zhihu.com/p/651783317


@dataclass
class Entry:

    website: str
    username: str
    password: str = field(repr=False)
    note: str = ''

    def __post_init__(self):  # 自动检查输入数据是否不合要求,会自动在init后检查
        if not isinstance(self.website, str):
            raise TypeError("网站名称必须为字符串")
        if not isinstance(self.username, str):
            raise TypeError("用户名必须为字符串")
        if not isinstance(self.password, str):
            raise TypeError("密码必须为字符串")
        if not isinstance(self.note, str):
            raise TypeError("备注必须为字符串")

        if not self.website.strip():
            raise ValueError("网站名称不能为空")
        if not self.username.strip():
            raise ValueError("用户名不能为空")
        if not self.password:
            raise ValueError("密码不能为空")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod  # 这个是调用类方法前必须的
    def from_dict(cls, data: dict) -> 'Entry':  # Entry 类本身还没有完成定义,使用引号目的为前向引用
        # 第一个参数始终是类本身（通常命名为 cls）
        return cls(**data)


# a=Account('bill','hello123')
# print(a) #不会输出hello123

# 序列化:将对象转换成便于存储或传输的数据格式。
# 反序列化:将存储的数据恢复成程序中的对象

# 解包：*[list]：解包为位置参数
# **{dict}:解包为关键字参数
