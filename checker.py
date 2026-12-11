"""密码强度检测模块：基于长度、字符种类和规律性进行评分。"""
import string

# 课程演示用的小型弱口令集合，并非完整的泄露密码库。
# 统一存小写，检测时忽略大小写和首尾空白；不会修改实际保存的密码。
COMMON_WEAK_PASSWORDS = frozenset({
    "123456", "12345678", "123456789", "1234567890", "654321",
    "111111", "000000", "password", "password1", "password123",
    "password123!", "p@ssw0rd", "p@ssw0rd123!", "qwerty", "qwerty123",
    "qwertyuiop", "asdfgh", "zxcvbn", "abc123", "admin", "admin123",
    "administrator", "administrator123!", "letmein", "welcome", "welcome1",
    "welcome123", "iloveyou", "monkey", "dragon", "football", "sunshine",
})

class PasswordChecker:

    @staticmethod
    #是 Python 用于定义“静态方法”的装饰器，它让方法不接收 self 或 cls，适合放在类中但不依赖实例或类状态的函数。
    def check(pwd: str) -> tuple[int, list[str]]:
        """检测密码强度,返回0~100分及改进建议。"""

        if not isinstance(pwd, str):
            raise TypeError("密码必须为字符串")

        score = 0
        suggestions: list[str] = []
        length = len(pwd)

        if not pwd.strip():
            return 0, ["密码不能为空或纯空白字符"]

        # 1. 长度评分（最高60分）
        score += min(length * 4, 60)

        if length < 15:
            suggestions.append("建议将密码长度增加至至少15个字符")

        # 2. 大写字母（10分）
        if any(c in string.ascii_uppercase for c in pwd):
            score += 10
        else:
            suggestions.append("可以增加大写字母")

        # 3. 小写字母（10分）
        if any(c in string.ascii_lowercase for c in pwd):
            score += 10
        else:
            suggestions.append("可以增加小写字母")

        # 4. 数字（10分）
        if any(c in string.digits for c in pwd):
            score += 10
        else:
            suggestions.append("可以增加数字")

        # 5. 特殊字符（10分）
        if any(c in string.punctuation for c in pwd):
            score += 10
        else:
            suggestions.append("可以增加特殊字符")

        # 6. 连续重复字符检测（扣15分）
        # 例如 aaaa、1111
        if any(
            len(set(pwd[i:i + 4])) == 1
            for i in range(length - 3)
        ):
            score -= 15
            suggestions.append("避免连续重复相同的字符")

        # 7. 连续字符检测（扣20分）
        # 例如 abcd、1234、4321
        sequences = (
            string.ascii_lowercase,
            string.ascii_lowercase[::-1],#步长-1实现反转
            string.digits,
            string.digits[::-1]
        )
        #等价于
        #sequences = (
        #"abcdefghijklmnopqrstuvwxyz",
        #"zyxwvutsrqponmlkjihgfedcba",
        #"0123456789",
        #"9876543210"）

        if any(
            pwd[i:i + 4].lower() in seq
            for i in range(length - 3)
            for seq in sequences    #双层循环，套了两个for
        ):
            score -= 20
            suggestions.append("避免使用连续排列的字母或数字")

        # 8. 重复子串检测
        # 例如 abcabcabc、Aa1!Aa1!Aa1!
        #这里我们通过寻找字串可能的长度，然后反推回其可能的密码并与实际密码比较
        #https://leetcode.cn/problems/repeated-substring-pattern/description/?utm_source=chatgpt.com 而且是一道算法题,还有更简单的二拼直接判断return bool(pwd) and pwd in (pwd + pwd)[1:-1]
        for size in range(1, length // 2 + 1):#由于重复次数至少为 2，只需枚举前一半长度
            if (
                length % size == 0#可能的字串长度为size
                and pwd == pwd[:size] * (length // size)#比较是否相等
            ):
                score = min(score, 39)
                suggestions.append("避免使用具有重复周期的密码")
                break

        # 9. 根据密码长度限制最高得分
        if length < 8:
            score = min(score, 39)
        elif length < 12:
            score = min(score, 69)

        # 常见弱口令即使字符种类丰富也应判为“弱”，保留原有更低分数。
        if pwd.strip().casefold() in COMMON_WEAK_PASSWORDS:
            score = min(score, 39)
            suggestions.append("避免使用常见弱口令，请改用独特的长密码")

        # 10. 保证分数始终位于0~100之间
        score = max(0, min(score, 100))

        return score, suggestions

    @staticmethod
    def get_level(score: int) -> str:
        """根据分数返回密码强度等级。"""

        if score < 40:
            return "弱"
        elif score < 70:
            return "一般"
        elif score < 90:
            return "较强"
        else:
            return "强"
