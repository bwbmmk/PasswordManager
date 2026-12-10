import os 
import base64
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


#.bin  binary，二进制文件
def load_creat_salt(path='salt.bin'):
    if os.path.exists(path):
        with open(path,'rb') as p:
            return p.read()
    else:
        salt=os.urandom(16)
        #生成 16 个随机字节的函数，通常用于加密、哈希和签名等安全应用。
        with open(path,'wb') as p:
            p.write(salt)
            return salt


def derive_key(password, salt):

    kdf = PBKDF2HMAC(#创建kdf对象
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=200_000
    )
    #algorithm	使用 HMAC-SHA256 作为底层伪随机函数
    #length	派生出的原始密钥长度，单位为字节
    #iterations	迭代次数,使暴力破解变非常缓慢

    key=kdf.derive(password.encode())#它接收字节类型的主密码，返回 32 字节的原始密钥key。
    #而fernet需要44字节的key

    key=base64.urlsafe_b64encode(key)
    #它接受 bytes-like object（字节串）s，返回使用 URL 和文件名安全的字母表进行编码后的 Base64 字节串。
    #增加约33%的字节，并保持四位对齐，也就是4的倍数
    #print(len(key))#44
    return key

