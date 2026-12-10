import json
import os

from copy import deepcopy#浅拷贝只拷贝列表，不拷贝内部元素

from crypto_engine import CipherBase
from models import Entry
from crypto_engine import FernetCipher, load_creat_salt


class PasswordVault:
    # 依赖倒置原则,依赖注入
    def __init__(self, cipher: CipherBase, path: str = 'vault.dat'):
        self._cipher = cipher
        self._path = path
        self._entries: list[Entry] = []

    def save(self) -> None:
        data = [entry.to_dict() for entry in self._entries]
        plain = json.dumps(data, ensure_ascii=False)
        token = self._cipher.encrypt(plain)

        tmp_path = self._path + ".tmp"

        try:
            with open(tmp_path, "wb") as f:
                f.write(token)
                f.flush()
                os.fsync(f.fileno())

            os.replace(tmp_path, self._path)

        finally:
            # 尝试清理残留的临时文件
            try:
                os.remove(tmp_path)
            except FileNotFoundError:
                pass
            except OSError:
                pass#因为临时文件清理属于辅助操作，我们不希望清理时产生的新异常掩盖原本的保存异常。不过，正式的软件通常应该记录清理失败的日志，而不是完全忽略。

    def load(self) -> None:
        with open(self._path, 'rb') as f:
            token = f.read()
        plain = self._cipher.decrypt(token)

        data = json.loads(plain)
        if not isinstance(data, list):
            raise ValueError("密码库数据格式错误")
        self._entries = [Entry.from_dict(item) for item in data]

    def add(self,entry:Entry)-> bool:
        if not isinstance(entry,Entry):
            raise TypeError('必须传入Entry对象')
        
        if any(
            item.website==entry.website
            and item.username==entry.username
            for item in self._entries
                ):
            return False

        self._entries.append(deepcopy(entry))#避免外部操作修改内部
        return True
        
    def get_all(self) -> list[Entry]:
        return deepcopy(self._entries)#避免外部操作影响原密码库

    def search(self, keyword: str) -> list[Entry]:
        if not isinstance(keyword,str):
            raise TypeError('您的输入不是字符串')
        keyword=keyword.strip().casefold()#casefold()用于将字符串转换为更彻底的小写形式
        _list=[item for item in self._entries if
            keyword in item.website.casefold() 
            or keyword in item.username.casefold()
            ]
        return deepcopy(_list)

    def update(self,website: str,username: str,new_entry: Entry) -> bool:
        #原来的网站名称,原来的用户名,修改后的完整 Entry 对象

        if not all([isinstance(website,str),isinstance(username,str)]):
            raise TypeError('你要修改的网站和用户名都必须为字符串')
        if not isinstance(new_entry,Entry):
            raise TypeError('你修改后的对象必须为Entry类型')
        
        index=-1
        for i,item in enumerate(self._entries):
            if item.username==username and item.website==website:
                index=i
                break
        if index==-1:
            return False
        
        if any(
            i!=index
            and item.website==new_entry.website
            and item.username==new_entry.username
            for i,item in enumerate(self._entries)
            ):
            return False
        
        self._entries[index]=deepcopy(new_entry)
        return True

    def delete(self, website: str, username: str)-> bool:
        #复制update即可
        if not all([isinstance(website,str),isinstance(username,str)]):
            raise TypeError('你要删除的网站和用户名都必须为字符串')
        index=-1
        for i,item in enumerate(self._entries):
            if item.username==username and item.website==website:
                index=i
                break
        if index==-1:
            return False

        self._entries.pop(index)
        return True


if __name__ == "__main__":
    from crypto_engine import FernetCipher, load_creat_salt

    salt = load_creat_salt("test_salt.bin")
    cipher = FernetCipher("Master123", salt)
    vault = PasswordVault(cipher, "test_vault.dat")

    #assert断点检查，true则继续
    # 1. 新增测试
    assert vault.add(Entry("GitHub", "user1", "Test123"))
    assert vault.add(Entry("QQ", "user2", "Test456"))

    # 2. 重复检测
    assert not vault.add(Entry("GitHub", "user1", "Test789"))

    # 3. 查询测试
    assert len(vault.search("git")) == 1
    assert len(vault.get_all()) == 2

    # 4. 修改测试
    assert vault.update(
        "GitHub", "user1",
        Entry("GitHub", "user1", "NewPassword")
    )

    assert vault.search("github")[0].password == "NewPassword"

    # 5. 删除测试
    assert vault.delete("QQ", "user2")
    assert not vault.delete("QQ", "user2")

    # 6. 防御性拷贝测试
    records = vault.get_all()
    records[0].password = "Changed"
    records.clear()

    assert len(vault.get_all()) == 1
    assert vault.get_all()[0].password == "NewPassword"

    # 7. 保存测试
    vault.save()

    # 8. 重新创建密码库和加密引擎
    new_cipher = FernetCipher("Master123", salt)
    new_vault = PasswordVault(new_cipher, "test_vault.dat")
    new_vault.load()

    assert new_vault.get_all() == vault.get_all()

    print("全部测试通过！")