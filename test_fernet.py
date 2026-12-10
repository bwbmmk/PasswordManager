from cryptography.fernet import Fernet
#cryptography 库提供的对称加密方案，内部已经封装了 AES 加密、HMAC 完整性校验等操作，不需要自己实现底层算法。
import os

key=Fernet.generate_key()
#Fernet 提供的密钥生成方法，用于##随机##生成一把符合 Fernet 格式要求的密钥。
f=Fernet(key)
#f 是一个 Fernet 对象，它持有我们传入的密钥，能够完成加密和解密操作。
#提供了两个核心方法：f.encrypt(),f.decrypt()，只接受输出dytes

##print(key)
##print(type(key))#bytes
##print(len(key))#44

##str.encode():str->dytes
##dytes.decode():dytes->str

password='python@123'
password=password.encode()

encrypted=f.encrypt(password)
decrypted=f.decrypt(encrypted).decode()

print(f'{password}\n{encrypted}\n{decrypted}')







