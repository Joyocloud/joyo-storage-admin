# HCICeph 存储管理平台

HCICeph 是一个基于 Ceph 分布式存储系统的自动化部署和管理平台，提供完整的存储集群生命周期管理功能。

## 项目概述

HCICeph 是一个企业级的 Ceph 存储集群管理工具，具有以下特点：

- **自动化部署**: 支持一键式 Ceph 集群部署和配置
- **容器化管理**: 基于 Docker 容器化部署所有 Ceph 服务组件
- **多服务支持**: 支持 Monitor、OSD、MDS、RGW、iSCSI Gateway 等多种服务
- **监控集成**: 内置监控和告警功能
- **高可用性**: 支持集群高可用和故障恢复
- **Web 界面**: 提供可视化的管理界面

## 功能特性

### 核心功能
- 🚀 自动化集群部署和初始化
- 🔧 服务管理（启动、停止、重启、删除）
- 📊 实时状态监控和健康检查
- 📝 配置管理和版本控制
- 🔍 日志查看和故障排查
- 🧪 性能测试和基准测试

### 支持的服务类型
- **基础服务**: NTP、ETCD、Monitor、Manager
- **存储服务**: OSD、MDS、RGW
- **网络服务**: iSCSI Gateway、NFS Gateway
- **监控服务**: Prometheus、Grafana、Zabbix
- **客户端**: CephFS、RBD、RGW 客户端

## 系统要求

### 硬件要求
- CPU: x86_64 或 ARM64 架构
- 内存: 至少 4GB RAM（推荐 8GB+）
- 存储: 至少 50GB 可用空间
- 网络: 千兆以太网或更高

### 软件要求
- 操作系统: CentOS 7/8, Ubuntu 18.04/20.04, Debian 10/11
- Python: 3.6+
- Docker: 19.03+
- Ansible: 2.9+

## 快速开始

### 1. 环境准备

确保所有节点满足以下条件：
- SSH 免密登录配置
- Docker 服务正常运行
- Python 3 环境
- 网络互通

### 2. 安装依赖

```bash
# 安装 Python 依赖
pip install -r requirement.txt

# 安装系统依赖
yum install -y ansible docker-ce
# 或
apt-get install -y ansible docker.io
```

### 3. 初始化系统

```bash
# 初始化 SSH 配置
deploy init setssh -s all -p your_password

# 检查主机连通性
deploy init checkssh -s all

# 初始化数据库
deploy init initdb -i /hciceph/data/config.yml
```

### 4. 准备环境

```bash
# 检查所有主机环境
deploy prepare all

# 检查特定服务
deploy prepare checkdocker
deploy prepare checkpython
deploy prepare checkimage
```

### 5. 部署集群

```bash
# 运行完整部署
deploy run --really-run

# 或分步部署
deploy start all
```

## 使用指南

### 基本命令结构

```bash
deploy [命令] [子命令] [选项]
```

### 常用命令示例

#### 服务管理
```bash
# 查看服务状态
deploy list all
deploy list osd
deploy list mon

# 启动服务
deploy start osd -s host1,host2
deploy start mon

# 停止服务
deploy stop osd -s host1
deploy stop cluster

# 重启服务
deploy restart mds
```

#### 配置管理
```bash
# 查看配置
deploy db list config
deploy db get config -a key_name

# 设置配置
deploy db set config -a key_name -a value

# 导入导出配置
deploy db addimport any -i import_file.yml
```

#### 监控和日志
```bash
# 查看集群健康状态
deploy probe cluster-health

# 查看 OSD 树状图
deploy probe osdtree

# 查看日志
deploy logs mon -s host1
deploy logs osd -f  # 实时跟踪
```

#### 工具功能
```bash
# 性能测试
hcitest fio swrite -b 4k -t 60
hcitest rados small -t 300

# 备份恢复
deploy tools backup
deploy tools restore-etcd

# 集群维护
deploy tools mvosd -n osd_id -s new_host
```

### 配置文件结构

项目使用 YAML 格式的配置文件，主要配置文件包括：

- `config.yml`: 主配置文件
- `configosd.yml`: OSD 配置
- `autorun.yml`: 自动化运行配置
- `ceph.defaults`: Ceph 默认配置

示例配置：
```yaml
global:
  CLUSTERNAME: "ceph"
  PUBLICNET: "192.168.1.0/24"
  CLUSTERNET: "192.168.2.0/24"

hosts:
  - node1
  - node2
  - node3

disks:
  node1: ["/dev/sdb", "/dev/sdc"]
  node2: ["/dev/sdb"]
```

## 目录结构

```
.
├── library/          # 核心库文件
│   ├── hcimodule.py     # 主模块
│   ├── hcibasetype.py   # 基础类型
│   ├── hcicheck.py      # 检查功能
│   └── hcisql.py        # 数据库操作
├── templates/        # Ansible 模板
│   ├── clusterop.yml    # 集群操作
│   ├── checkhostinfo.yml # 主机检查
│   └── status.yml       # 状态检查
├── tools/            # 工具脚本
│   ├── hc.py            # 主工具
│   ├── getinfo          # 信息获取
│   └── dockerconf       # Docker 配置
├── joyocron/         # 定时任务
│   ├── joyocron.py      # 定时任务主程序
│   └── joyocron.yaml    # 定时任务配置
├── log/              # 日志目录
├── data/             # 数据目录
├── requirement.txt   # Python 依赖
└── deploy            # 主部署脚本
```

## 高级功能

### 自动化部署

使用 `joyorun.py` 进行自动化部署：

```bash
# 导出配置
joyorun export -i autorun.yml

# 初始化部署
joyorun init -i autorun.yml

# 完整运行
joyorun run -i autorun.yml
```

### 监控集成

项目集成多种监控方案：
- Prometheus + Grafana 监控
- Zabbix 告警
- 自定义健康检查

### 高可用配置

支持以下高可用特性：
- Monitor 多节点部署
- Manager 主动-备援模式
- RGW 多站点配置
- VIP 浮动IP故障转移

## 故障排除

### 常见问题

1. **SSH 连接失败**
   ```bash
   deploy init setssh -s hostname -p password
   deploy init checkssh -s hostname
   ```

2. **Docker 服务异常**
   ```bash
   systemctl restart docker
   deploy prepare checkdocker
   ```

3. **集群健康状态异常**
   ```bash
   deploy probe cluster-health
   deploy clear auth  # 清理认证信息
   ```

4. **磁盘问题**
   ```bash
   deploy clear zaposd -s hostname --really-clear
   ```

### 日志查看

日志文件位置：
- `/var/log/hciceph.log`: 主日志
- `/var/log/hcitest.log`: 测试日志
- Docker 容器日志: `deploy logs [service]`

## 开发指南

### 代码结构

项目采用模块化设计：
- `hcicom.py`: 通用工具函数
- `hcimodule.py`: 命令处理模块
- `hcicluster.py`: 集群操作
- `hciinit.py`: 初始化功能

### 添加新功能

1. 在相应的库文件中实现功能
2. 在 `hciceph.py` 中添加命令解析
3. 在 `hcimodule.py` 中注册处理函数
4. 添加相应的模板文件（如需要）

### 测试

```bash
# 单元测试
python3 -m pytest tests/

# 功能测试
hcitest net -s all
hcitest fio swrite -b 4k -t 60
