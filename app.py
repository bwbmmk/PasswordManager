from pathlib import Path#Path 可以将文件路径封装成一个对象，并提供各种操作路径的方法。

from crypto_engine import FernetCipher, load_creat_salt
from models import Entry
from vault import PasswordVault
from checker import PasswordChecker

import os

from getpass import getpass#使用方式与 input() 基本相同,不显示输入内容

class App:
    def __init__(self) -> None:
        # 1. 获取当前源代码所在的目录
        path=Path(__file__).resolve().parent
        
        self._data_dir=path / 'data/'
        self._data_dir.mkdir(parents=True,exist_ok=True)
        #parents=True	如果上级目录不存在，一并创建
        #exist_ok=True	如果目录已经存在，不因此抛出异常

        self._salt_path=self._data_dir/'salt.bin'
        self._vault_path=self._data_dir/'vault.dat'

        self._vault: PasswordVault | None = None



    def _is_initialized(self) -> bool:#是否初始化
        salt_exists = self._salt_path.exists()
        vault_exists = self._vault_path.exists()

        if salt_exists and vault_exists:
            return True

        if not salt_exists and not vault_exists:
            return False

        raise ValueError("密码库文件不完整，请检查数据目录")



    def _initialize(self) -> bool:#初始化
        if self._is_initialized():
            return False
        print('用户首次使用需要设置主密码')

        master_pwd = getpass("请设置主密码：")
        confirm_pwd = getpass("请再次输入主密码：")

        if master_pwd!=confirm_pwd:
             print('您两次密码不一致')
             return False

        score, suggestions = PasswordChecker.check(master_pwd)

        if score < 70 or len(master_pwd) < 15:
            print(f"主密码强度不足，当前评分：{score}")

            for suggestion in suggestions:
                print(f"- {suggestion}")

            return False

        salt_created = False

        try:
            salt = os.urandom(16)

            with open(self._salt_path, "xb") as f:#xb	创建文件 抛出 FileExistsError
                salt_created = True
                f.write(salt)
                f.flush()
                os.fsync(f.fileno())

            cipher = FernetCipher(master_pwd, salt)
            vault = PasswordVault(cipher, str(self._vault_path))

            vault.save()

            self._vault = vault

        finally:
            # 只清理本次创建的盐，且密码库尚未建立
            if salt_created and not self._vault_path.exists():
                try:
                    self._salt_path.unlink(missing_ok=True)#Path.unlink() 用于删除文件，其中 missing_ok=True 表示文件不存在时不抛出 FileNotFoundError。
                except OSError:
                    print("初始化清理失败，请检查数据目录")

        print('congratulations!,初始化成功')
        return True



    def _login(self) -> bool:#登录
        if not self._is_initialized():
            return False
        
        salt = self._salt_path.read_bytes()#read_bytes()读取二进制数据
        if len(salt) != 16:
            raise ValueError("盐文件格式错误或已损坏")

        for attempt in range(1, 4):

            master_pwd = getpass("请输入主密码：")
            cipher=FernetCipher(master_pwd,salt)
            vault=PasswordVault(cipher, str(self._vault_path))

            try:
                vault.load()
            except ValueError as e:
                print(e)
                print(f'登录失败，你还剩余{3-attempt}次登录次数')
                continue
            self._vault=vault
            print('login successfully')
            return True
        print('程序已退出')
        return False



    def _require_vault(self) -> PasswordVault:
        """检查密码库是否解锁，并返回密码库对象。"""

        if self._vault is None:
            raise ValueError("密码库尚未解锁")

        return self._vault




    def _save_changes(self) -> bool:
        vault = self._require_vault()

        try:
            vault.save()

        except OSError as e:
            print(f"保存失败：{e}")

            try:
                vault.load()

            except (OSError, ValueError, TypeError) as rollback_error:
                self._vault = None
                raise RuntimeError(
                    "密码库回滚失败，已停止后续操作"
                    ) from rollback_error
            #异常链（Exception Chaining）它既能够向上层传递更加符合业务语义的异常，又能够保留原始异常作为原因
            #意思差不多是其导致这个原因的直接原因是什么
            #https://blog.csdn.net/StepLens/article/details/154574321#:~:text=%E5%9C%A8Python%E7%9A%84%E5%BC%82%E5%B8%B8%E5%A4%84%E7%90%86%E6%9C%BA%E5%88%B6%E4%B8%AD%EF%BC%8C%20raise%20from,%E8%AF%AD%E5%8F%A5%E6%8F%90%E4%BE%9B%E4%BA%86%E4%B8%80%E7%A7%8D%E6%98%8E%E7%A1%AE%E8%A1%A8%E8%BE%BE%E5%BC%82%E5%B8%B8%E9%93%BE%EF%BC%88exception%20chaining%EF%BC%89%E7%9A%84%E6%96%B9%E5%BC%8F%E3%80%82%20%E5%AE%83%E5%85%81%E8%AE%B8%E5%BC%80%E5%8F%91%E8%80%85%E5%9C%A8%E6%8D%95%E8%8E%B7%E4%B8%80%E4%B8%AA%E5%BC%82%E5%B8%B8%E7%9A%84%E5%90%8C%E6%97%B6%EF%BC%8C%E6%8A%9B%E5%87%BA%E5%8F%A6%E4%B8%80%E4%B8%AA%E6%9B%B4%E7%AC%A6%E5%90%88%E5%BD%93%E5%89%8D%E4%B8%8A%E4%B8%8B%E6%96%87%E9%80%BB%E8%BE%91%E7%9A%84%E6%96%B0%E5%BC%82%E5%B8%B8%EF%BC%8C%E5%B9%B6%E4%BF%9D%E7%95%99%E5%8E%9F%E5%A7%8B%E5%BC%82%E5%B8%B8%E7%9A%84%E4%BF%A1%E6%81%AF%EF%BC%8C%E4%BB%8E%E8%80%8C%E5%A2%9E%E5%BC%BA%E9%94%99%E8%AF%AF%E8%BF%BD%E8%B8%AA%E7%9A%84%E5%8F%AF%E8%AF%BB%E6%80%A7%E5%92%8C%E8%B0%83%E8%AF%95%E6%95%88%E7%8E%87%E3%80%82%20%E5%BD%93%E4%BD%8E%E5%B1%82%E5%BC%82%E5%B8%B8%E8%A2%AB%E5%B0%81%E8%A3%85%E4%B8%BA%E9%AB%98%E5%B1%82%E6%8A%BD%E8%B1%A1%E5%BC%82%E5%B8%B8%E6%97%B6%EF%BC%8C%E4%BF%9D%E7%95%99%E5%8E%9F%E5%A7%8B%E5%BC%82%E5%B8%B8%E6%9C%89%E5%8A%A9%E4%BA%8E%E5%AE%9A%E4%BD%8D%E9%97%AE%E9%A2%98%E6%A0%B9%E6%BA%90%E3%80%82

            print("已撤销本次修改")
            return False

        return True



    def _display_entries(self, records: list[Entry]) -> None:#展示密码本
        if len(records)==0:
            print('无记录')
            return

        
        print(f"{'ID':<6}{'Website':<20}{'Username':<20}{'Password'}")#:<12	左对齐，最小宽度12。   :>12	右对齐。   :^12	居中对齐
        for i, item in enumerate(records, start=1):
            print(
                f"{i:<6}"
                f"{item.website:<20}"
                f"{item.username:<20}"
                f"{'********'}"
            )

        try:
            choice = int(input("请选择记录编号,0退出:"))
        except ValueError:
            print("请输入有效数字")
            return
        
        if choice == 0:
            return
        if not 1 <= choice <= len(records):
            print("编号超出范围")
            return

        entry = records[choice - 1]
        print("\n========== 记录详情 ==========")
        print(f"网站：{entry.website}")
        print(f"用户名：{entry.username}")
        print(f"密码：{entry.password}")
        print(f"备注：{entry.note}")
        print("==============================")




    def _find_entry(self,website: str,username: str) -> Entry | None:

        vault = self._require_vault()

        return next(
            (
                item for item in vault.get_all()
                if item.website == website
                and item.username == username
            ),
            None)




    def _check_password(self, password: str) -> bool:
        """展示密码强度，并判断用户是否接受该密码。"""

        score, suggestions = PasswordChecker.check(password)
        level = PasswordChecker.get_level(score)

        print(f"密码评分：{score}/100")
        print(f"密码强度：{level}")

        for suggestion in suggestions:
            print(f"- {suggestion}")

        if score < 70:
            confirm = input("密码强度不足，是否继续保存？(y/n):")
            return confirm.strip().lower() == "y"

        return True



        
    def _add(self) -> None:
        print("进入添加功能\n")

        vault=self._require_vault()
        
        website = input("请输入网站名称：").strip()
        username = input("请输入用户名：").strip()
        password = getpass("请输入账户密码：")
        note = input("请输入备注（可为空）：")


        if not self._check_password(password):
            print("已取消添加")
            return
            
        try:
            entry=Entry(website,username,password,note)
        except(TypeError,ValueError) as e:
            print('创建失败')
            print(e)
            return

        if not vault.add(entry):
            print('条目重复')
            return

        if self._save_changes():
            print('添加成功')



    def _show_all(self) -> None:
        print("进入查看全部功能\n")
        vault = self._require_vault()   

        records=vault.get_all()
        self._display_entries(records)



    def _search(self) -> None:
        print("进入搜索功能")
        vault = self._require_vault()

        key=input('请输入你的搜索关键词：') 
        records=vault.search(key)
        self._display_entries(records)




    def _update(self) -> None:
        print("进入修改功能")
        vault = self._require_vault()   

        print("\n========== 修改密码记录 ==========")
        website=input('请输入原网站名称：').strip()
        username=input('请输入原用户名：').strip()

        old_entry = self._find_entry(website, username)

        if old_entry is None:
            print('未找到记录')
            return

        print('注意!：默认回车为不修改，如需修改，请输入修改后的内容')
        new_website = (
            input(f"新网站 [{old_entry.website}]:").strip()
            or old_entry.website
        )

        new_username = (
            input(f"新用户名 [{old_entry.username}]:").strip()
            or old_entry.username
        )

        while True:
            new_password = (
                getpass("新密码（回车保留原密码）：")
                or old_entry.password
            )

            if new_password != old_entry.password:
                if not self._check_password(new_password):
                    print("请重新输入密码")
                    continue

            break

        note_input = input(f"(输入/clear可清空)新备注 [{old_entry.note}]:")
        if note_input == "/clear":
            new_note = ""
        else:
            new_note = note_input or old_entry.note

        try:
            new_entry = Entry(
                new_website,
                new_username,
                new_password,
                new_note
                )
        except (TypeError, ValueError) as e:
            print(f"修改失败：{e}")
            return
        if not vault.update(website, username, new_entry):
            print("修改失败，目标不存在或条目重复")
            return
        if self._save_changes():
            print("修改成功")

     

    def _delete(self) -> None:
        print("进入删除功能")
        vault = self._require_vault()

        print("\n========== 删除密码记录 ==========")

        website = input("请输入网站名称：").strip()
        username = input("请输入用户名：").strip()

        # 1. 精确查找目标条目
        entry = self._find_entry(website, username)

        if entry is None:
            print("未找到对应记录")
            return

        # 2. 展示待删除的记录，不显示明文密码
        print("\n找到以下记录:")
        print(f"网站：{entry.website}")
        print(f"用户名：{entry.username}")
        print("密码：********")
        print(f"备注：{entry.note}")

        # 3. 确认删除
        confirm = input("\n确定删除该记录?(y/n):")

        if confirm.strip().lower() != "y":
            print("已取消删除")
            return

        # 4. 删除内存中的记录
        if not vault.delete(website, username):
            print("删除失败，目标记录不存在")
            return

        # 5. 加密保存
        if self._save_changes():
            print("删除成功")




    def _invalid(self) -> None:
        print("选项无效")


    def _menu(self)->None :#以函数自身为值的分发表
        actions = {
        "1": self._add,
        "2": self._show_all,
        "3": self._search,
        "4": self._update,
        "5": self._delete
        }
        while True:
            print(
            '\n========== 本地密码管理器 ==========\n'
            '1. 添加密码 \n'
            '2. 查看全部记录 \n'
            '3. 搜索密码 \n'
            '4. 修改密码\n'
            '5. 删除密码\n'
            '0. 退出程序\n'
            '===================================='
            )
            choice=input('请输入您的选择\n>').strip()
            if choice == '0':
                print('程序退出')
                break
            func=actions.get(choice,self._invalid)
            func()
            


    def run(self)->None:
        try:
            if self._is_initialized():
                success = self._login()
            else:
                success = self._initialize()

            if not success:
                return

            self._menu()

        except (KeyboardInterrupt, EOFError):#处理Ctrl+C操作
            print("\n用户中断操作,程序退出")

        except (ValueError, OSError) as e:
            print(f"程序运行失败：{e}")

        finally:
            self._vault = None

            


if __name__ == "__main__":
    app = App()
    app.run()
