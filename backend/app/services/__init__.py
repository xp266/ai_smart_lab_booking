"""业务逻辑层：承接 api 层传入的参数，返回领域对象或抛出业务异常。

约定：
- api 层只做参数绑定与响应组装，不直接写查询/事务
- service 层不感知 HTTP，只抛 BusinessException
"""
