<template>
  <div>
    <el-container style="min-height: 100vh;">
      <el-header style="display: flex;align-items: center;background-color: #ffffff;border-bottom: 1px solid #e4e7ed;">
        <div style="display: flex;align-items: center;gap: 10px;color: #000000;font-size: 25px;font-weight: bold;">
          <img src="/logo.png" alt="实验室智能预约系统" style="display: block;width: 36px;height: 36px;object-fit: contain;" />
          <span>实验室智能预约系统</span>
        </div>
      </el-header>
      <el-container>
        <el-aside width="200px">
          <el-menu style="height: 100%;" router :default-active="route.path">
            <el-menu-item index="/manager/home">
              <el-icon><Menu /></el-icon>
              <span>系统首页</span>
            </el-menu-item>
            <el-menu-item index="/manager/lab">
              <el-icon><House /></el-icon>
              <span>实验室管理</span>
            </el-menu-item>
            <el-menu-item index="/manager/device">
              <el-icon><Setting /></el-icon>
              <span>设备管理</span>
            </el-menu-item>
            <el-menu-item index="/manager/user">
              <el-icon><User /></el-icon>
              <span>用户管理</span>
            </el-menu-item>
          </el-menu>
        </el-aside>
        <el-main>
          <router-view></router-view>
        </el-main>
      </el-container>
    </el-container>
  </div>
</template>


<script setup lang="ts">
import { Menu,House,Setting,User} from '@element-plus/icons-vue'
import { useRoute } from 'vue-router'

const route = useRoute()
</script>
