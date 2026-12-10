from abc import ABC, abstractmethod
#ABC	用于定义抽象基类
#abstractmethod	用于将方法标记为抽象方法
from cryptography.fernet import Fernet
from pbkdf2 import derive_key,load_creat_salt
from cryptography.fernet import Fernet, InvalidToken#对异常行为进行捕获和转换

#我们约定一个基本密码方法,使其为ABC的子类,并约定抽象方法,使其子类均满足该方法
#https://zhuanlan.zhihu.com/p/682337642

class CipherBase (ABC):
    @abstractmethod
    def encrypt(self, plain: str) ->bytes:
        ...#表示占位

    @abstractmethod    
    def decrypt(self, token: bytes)->str:
        ...#表示占位

class FernetCipher(CipherBase):#这里是一个加密解密器,只有你password是对的才能有对的密钥,才可以实现密文的解密.
    def __init__(self, password: str, salt: bytes):
        #我们只在这里进行一次派生密钥,该例所有的加密解密就无需再派生密钥,节省性能开销
        key=derive_key(password,salt)
        self._fernet=Fernet(key)

    def encrypt(self, plain: str) -> bytes:
        encrypted=self._fernet.encrypt(plain.encode())#这里可以自行进行加密操作
        return encrypted
    
    def decrypt(self, token: bytes) -> str:
        try:
            decrypted=self._fernet.decrypt(token).decode()
            return decrypted
        except InvalidToken as e:
            raise ValueError(
                '主密码错误，或文件已被篡改'
                ) from e
        

if __name__=='__main__':
    salt = load_creat_salt()

    cipher = FernetCipher("Master123", salt)

    encrypted = cipher.encrypt("Hello World")
    decrypted = cipher.decrypt(encrypted)

    print(encrypted)
    print(decrypted)