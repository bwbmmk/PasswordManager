值得一提的是，该父目录里的测试文件全部由ai编写，用于加快进度，不过这里会简单的写一些测试知识点

unittest 是 Python 自带的单元测试框架，不需要额外安装。

2.1 最基本的测试类
先看一个简单的例子：
import unittest

def add(a, b):
    return a + b

class TestAdd(unittest.TestCase):

    def test_positive(self):
        self.assertEqual(add(1, 2), 3)

    def test_negative(self):
        self.assertEqual(add(-1, -2), -3)
if __name__ == "__main__":
    unittest.main()

这里有三个新知识点。

① unittest.TestCase

这是 unittest 提供的测试基类。继承它以后，我们就能够使用各种测试断言方法。

② test_ 方法名前缀

测试框架默认会自动寻找以 test_ 开头的方法，并逐个执行。

不需要我们手动调用：
test.test_positive()test.test_negative()

③ unittest.main()

负责运行当前模块中的测试，并统计测试结果。

上述代码运行后，输出类似：
..
----------------------------------------------------------------------
Ran 2 tests in 0.001s
OK

其中每个 . 代表一个通过的测试。



2.2 unittest 的断言方法
相比普通的 assert，unittest 提供了更加丰富的断言。
方法	判断内容
self.assertEqual(a, b)	a == b
self.assertNotEqual(a, b)	a != b
self.assertTrue(a)	a 的布尔值为真
self.assertFalse(a)	a 的布尔值为假
self.assertIs(a, b)	a is b
self.assertIsNone(a)	a is None
self.assertIsInstance(a, T)	a 是否属于指定类型
self.assertIn(a, b)	a 是否存在于 b 中
self.assertRaises(Error)	是否抛出指定异常

这些断言基本能够覆盖我们之前编写的所有测试。

unittest 提供了：
setUp()：每个测试方法执行前调用，用于初始化操作。若setUp失败，则该测试方法不会执行，teardown也不会执行 
tearDown()：每个测试方法执行后调用，用于清理操作，无论测试是否成功都会执行 



tempfile：临时文件与目录
