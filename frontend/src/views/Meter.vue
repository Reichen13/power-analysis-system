<template>
  <div class="meter-page">
    <el-card>
      <template #header>
        <div style="display: flex; justify-content: space-between; align-items: center">
          <span>电表管理</span>
          <div>
            <el-select
              v-model="selectedCommunity"
              placeholder="筛选小区"
              clearable
              @change="loadData"
              style="width: 200px; margin-right: 10px"
            >
              <el-option
                v-for="comm in communities"
                :key="comm.id"
                :label="comm.name"
                :value="comm.id"
              />
            </el-select>
            <el-button @click="downloadTemplate">
              <el-icon><Download /></el-icon>
              下载 Excel 模板
            </el-button>
            <el-button type="warning" @click="showImportDialog">
              <el-icon><Upload /></el-icon>
              Excel导入
            </el-button>
            <el-button type="primary" @click="showAddDialog">
              <el-icon><Plus /></el-icon>
              添加电表
            </el-button>
          </div>
        </div>
      </template>

      <el-table :data="meters" stripe v-loading="loading" row-key="id">
        <!-- 展开行：显示精细化标签 -->
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="expand-labels">
              <el-descriptions :column="4" border size="small">
                <el-descriptions-item label="功能标签">
                  <el-tag
                    v-for="tag in (row.function_tags || [])"
                    :key="tag"
                    size="small"
                    style="margin-right: 4px"
                  >{{ tag }}</el-tag>
                  <span v-if="!row.function_tags?.length" style="color:#999">未设置</span>
                </el-descriptions-item>
                <el-descriptions-item label="区域标签">{{ row.area_tag || '未设置' }}</el-descriptions-item>
                <el-descriptions-item label="控制方式">{{ row.control_mode || '未设置' }}</el-descriptions-item>
                <el-descriptions-item label="成本属性">
                  <el-tag
                    v-if="row.cost_attribute"
                    :type="row.cost_attribute === '刚性成本' ? 'danger' : row.cost_attribute === '可优化' ? 'warning' : 'success'"
                    size="small"
                  >{{ row.cost_attribute }}</el-tag>
                  <span v-else style="color:#999">未设置</span>
                </el-descriptions-item>
                <el-descriptions-item label="重要等级">
                  <el-tag
                    v-if="row.importance_level"
                    :type="row.importance_level === '高' ? 'danger' : row.importance_level === '中' ? 'warning' : ''"
                    size="small"
                  >{{ row.importance_level }}</el-tag>
                  <span v-else style="color:#999">未设置</span>
                </el-descriptions-item>
                <el-descriptions-item label="责任人">{{ row.responsible_person || '未设置' }}</el-descriptions-item>
                <el-descriptions-item label="维护周期">{{ row.maintenance_cycle || '未设置' }}</el-descriptions-item>
                <el-descriptions-item label="计量角色">{{ meterRoleLabel(row.meter_role) }}</el-descriptions-item>
                <el-descriptions-item label="上级电表">{{ row.parent_meter_no || '无' }}</el-descriptions-item>
                <el-descriptions-item label="配电回路">{{ row.circuit_name || '未设置' }}</el-descriptions-item>
                <el-descriptions-item label="主要设备">{{ row.equipment_name || '未设置' }}</el-descriptions-item>
                <el-descriptions-item label="备注">{{ row.description || '无' }}</el-descriptions-item>
              </el-descriptions>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="meter_no" label="电表编号" min-width="120" />
        <el-table-column prop="community_name" label="所属小区" width="130" />
        <el-table-column prop="meter_type" label="电表类型" width="110" />
        <el-table-column label="计量角色" width="100">
          <template #default="{ row }">{{ meterRoleLabel(row.meter_role) }}</template>
        </el-table-column>
        <el-table-column prop="location" label="安装位置" min-width="160" show-overflow-tooltip />
        <el-table-column label="标签" width="140">
          <template #default="{ row }">
            <el-tag v-if="row.cost_attribute" size="small" :type="row.cost_attribute === '刚性成本' ? 'danger' : row.cost_attribute === '可优化' ? 'warning' : 'success'" style="margin-right:4px">
              {{ row.cost_attribute }}
            </el-tag>
            <el-tag v-if="row.area_tag" size="small" type="info">{{ row.area_tag }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="is_active" label="状态" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" @click="showEditDialog(row)">编辑</el-button>
            <el-button
              size="small"
              :type="row.is_active ? 'warning' : 'success'"
              @click="handleToggleActive(row)"
            >
              {{ row.is_active ? '停用' : '启用' }}
            </el-button>
            <el-popconfirm title="确定删除吗？" @confirm="handleDelete(row.id)">
              <template #reference>
                <el-button size="small" type="danger">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div style="margin-top: 16px; text-align: right">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.page_size"
          :total="pagination.total"
          :page-sizes="[20, 50, 100]"
          layout="total, sizes, prev, pager, next"
          @size-change="loadData"
          @current-change="loadData"
        />
      </div>
    </el-card>

    <!-- 添加/编辑对话框 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="680px" top="5vh">
      <el-form :model="formData" :rules="rules" ref="formRef" label-width="90px">
        <!-- 基础信息 -->
        <el-divider content-position="left"><b>基础信息</b></el-divider>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="电表编号" prop="meter_no">
              <el-input v-model="formData.meter_no" placeholder="请输入电表编号" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="所属小区" prop="community_id">
              <el-select v-model="formData.community_id" placeholder="请选择小区" style="width: 100%" @change="handleFormCommunityChange">
                <el-option
                  v-for="comm in communities"
                  :key="comm.id"
                  :label="comm.name"
                  :value="comm.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="电表类型" prop="meter_type">
              <el-select v-model="formData.meter_type" placeholder="请选择类型" style="width: 100%">
                <el-option label="公共照明" value="公共照明" />
                <el-option label="电梯" value="电梯" />
                <el-option label="水泵" value="水泵" />
                <el-option label="消防设备" value="消防设备" />
                <el-option label="配电设备" value="配电设备" />
                <el-option label="空调" value="空调" />
                <el-option label="充电桩" value="充电桩" />
                <el-option label="商业用电" value="商业用电" />
                <el-option label="物业用电" value="物业用电" />
                <el-option label="其他" value="其他" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="状态">
              <el-switch v-model="formData.is_active" active-text="启用" inactive-text="停用" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="安装位置" prop="location">
          <el-input v-model="formData.location" placeholder="请输入安装位置" />
        </el-form-item>

        <el-divider content-position="left"><b>供配电关系</b></el-divider>
        <el-alert
          title="边界表用于与其全部直接下级分表做月度电量平衡；系统只生成排查候选，不据此直接认定偷接或浪费。"
          type="info"
          :closable="false"
          show-icon
          style="margin-bottom: 16px"
        />
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="计量角色">
              <el-select v-model="formData.meter_role" style="width: 100%" @change="handleRoleChange">
                <el-option label="独立电表" value="standalone" />
                <el-option label="供电边界表" value="boundary" />
                <el-option label="下级分表" value="submeter" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="上级电表">
              <el-select
                v-model="formData.parent_meter_id"
                placeholder="选择同小区上级边界表"
                clearable
                filterable
                :disabled="formData.meter_role === 'boundary'"
                style="width: 100%"
              >
                <el-option
                  v-for="meter in parentMeterOptions"
                  :key="meter.id"
                  :label="`${meter.meter_no}${meter.circuit_name ? ' · ' + meter.circuit_name : ''}`"
                  :value="meter.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="配电回路">
              <el-input v-model="formData.circuit_name" placeholder="如：1号配电房/照明总路" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="主要设备">
              <el-input v-model="formData.equipment_name" placeholder="如：1-3号电梯、车库照明" />
            </el-form-item>
          </el-col>
        </el-row>

        <!-- 精细化标签 -->
        <el-divider content-position="left"><b>精细化管理标签</b></el-divider>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="功能标签">
              <el-select v-model="formData.function_tags" multiple placeholder="选择功能标签" style="width: 100%">
                <el-option label="照明" value="照明" />
                <el-option label="电梯" value="电梯" />
                <el-option label="水泵" value="水泵" />
                <el-option label="消防" value="消防" />
                <el-option label="空调" value="空调" />
                <el-option label="弱电" value="弱电" />
                <el-option label="其他" value="其他" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="区域标签">
              <el-select v-model="formData.area_tag" placeholder="请选择区域" style="width: 100%" clearable>
                <el-option label="地下室" value="地下室" />
                <el-option label="大堂" value="大堂" />
                <el-option label="园林" value="园林" />
                <el-option label="楼层" value="楼层" />
                <el-option label="商铺" value="商铺" />
                <el-option label="车库" value="车库" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="控制方式">
              <el-select v-model="formData.control_mode" placeholder="请选择控制方式" style="width: 100%" clearable>
                <el-option label="24h常开" value="24h常开" />
                <el-option label="时控" value="时控" />
                <el-option label="感应" value="感应" />
                <el-option label="人工" value="人工" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="成本属性">
              <el-select v-model="formData.cost_attribute" placeholder="请选择成本属性" style="width: 100%" clearable>
                <el-option label="刚性成本" value="刚性成本" />
                <el-option label="可优化" value="可优化" />
                <el-option label="可回收" value="可回收" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="重要等级">
              <el-select v-model="formData.importance_level" placeholder="等级" style="width: 100%" clearable>
                <el-option label="高" value="高" />
                <el-option label="中" value="中" />
                <el-option label="低" value="低" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="责任人">
              <el-input v-model="formData.responsible_person" placeholder="姓名" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="维护周期">
              <el-select v-model="formData.maintenance_cycle" placeholder="周期" style="width: 100%" clearable>
                <el-option label="每日" value="每日" />
                <el-option label="每周" value="每周" />
                <el-option label="每月" value="每月" />
                <el-option label="每季度" value="每季度" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="备注说明">
          <el-input v-model="formData.description" type="textarea" :rows="2" placeholder="请输入备注" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitLoading">保存</el-button>
      </template>
    </el-dialog>

    <!-- Excel导入对话框（不变） -->
    <el-dialog v-model="importDialogVisible" title="Excel批量导入用电数据" width="1000px">
      <el-steps :active="importStep" finish-status="success" style="margin-bottom: 20px">
        <el-step title="上传文件" />
        <el-step title="预览数据" />
        <el-step title="导入完成" />
      </el-steps>

      <!-- Step 1: 上传文件 -->
      <div v-if="importStep === 0">
        <el-alert
          title="导入说明"
          type="info"
          :closable="false"
          style="margin-bottom: 20px"
        >
          <p>1. 点击"下载模板"获取Excel导入模板</p>
          <p>2. 按模板格式填写用电数据（支持自动创建小区和电表）</p>
          <p>3. 上传填写好的Excel文件进行导入</p>
          <p style="color: #e6a23c; margin-top: 10px">
            <strong>提示：</strong>系统会根据"用电地址"自动推断电表类型（如电梯、水泵、照明等）
          </p>
        </el-alert>

        <el-form :model="importFormData" label-width="100px" style="margin-bottom: 20px">
          <el-form-item label="小区名称">
            <el-input
              v-model="importFormData.community_name"
              placeholder="可选：如果文件中没有小区名称列，请在此输入（如：梅里花苑）"
              clearable
            />
            <template #extra>
              <div style="color: #909399; font-size: 12px; margin-top: 5px">
                提示：供电局格式文件通常没有小区名称列，需要手动指定小区名称
              </div>
            </template>
          </el-form-item>
        </el-form>

        <el-card v-if="mappingState.required" shadow="never" style="margin-bottom: 20px; border-color: #d97706">
          <template #header>
            <strong>确认自定义表格字段</strong>
          </template>
          <el-alert
            title="系统没有擅自猜列。请把原表列名对应到系统字段，然后再次点击“预览数据”。"
            type="warning"
            :closable="false"
            style="margin-bottom: 14px"
          />
          <el-row :gutter="12">
            <el-col v-for="field in powerMappingFields" :key="field.key" :span="12">
              <el-form-item :label="field.label" :required="field.required" label-width="110px">
                <el-select v-model="mappingState.fields[field.key]" clearable filterable placeholder="选择原表列" style="width: 100%">
                  <el-option v-for="column in mappingState.columns" :key="column" :label="column" :value="column" />
                </el-select>
              </el-form-item>
            </el-col>
          </el-row>
        </el-card>

        <el-upload
          ref="uploadRef"
          drag
          :auto-upload="false"
          :limit="1"
          :on-change="handleFileChange"
          accept=".xlsx,.xls,.csv"
        >
          <el-icon class="el-icon--upload"><upload-filled /></el-icon>
          <div class="el-upload__text">
            拖拽文件到此处或 <em>点击上传</em>
          </div>
          <template #tip>
            <div class="el-upload__tip">支持 xlsx/xls/csv，单次最多上传1个文件</div>
          </template>
        </el-upload>
      </div>

      <!-- Step 2: 预览数据 -->
      <div v-if="importStep === 1">
        <el-alert
          :title="`数据验证完成：共${previewData.total}条，有效${previewData.valid}条，无效${previewData.invalid}条`"
          :type="previewData.invalid > 0 ? 'warning' : 'success'"
          :closable="false"
          style="margin-bottom: 15px"
        />

        <el-alert
          v-if="previewData.multi_sheet_info?.is_multi_sheet"
          type="info"
          :closable="false"
          style="margin-bottom: 15px"
        >
          <template #title>
            <span>供电局格式文件：已读取 {{ previewData.multi_sheet_info.sheet_count }} 个月份的数据</span>
          </template>
          <div style="margin-top: 5px">
            <strong>小区名称：</strong>{{ previewData.multi_sheet_info.community_name || '未指定' }}
            <span v-if="!previewData.multi_sheet_info.community_name" style="color: #e6a23c; margin-left: 10px">
              ⚠️ 建议返回上一步指定小区名称
            </span>
          </div>
          <div style="margin-top: 5px">
            <strong>主备表处理：</strong>导入时保留每块物理电表明细，不按地址文字自动合并；请在“线路与现场知识”中建立供电组合后按组合分析。
          </div>
        </el-alert>

        <div v-if="previewData.new_communities?.length > 0 || previewData.new_meters?.length > 0" style="margin-bottom: 15px">
          <el-alert type="warning" :closable="false">
            <template #title>
              <span>将自动创建以下数据：</span>
            </template>
            <div v-if="previewData.new_communities?.length > 0" style="margin-top: 5px">
              <strong>新小区：</strong>
              <el-tag v-for="comm in previewData.new_communities" :key="comm" size="small" style="margin-right: 5px">
                {{ comm }}
              </el-tag>
            </div>
            <div v-if="previewData.new_meters?.length > 0" style="margin-top: 5px">
              <strong>新电表：</strong>{{ previewData.new_meters.length }} 个
              <el-popover placement="bottom" :width="400" trigger="click">
                <template #reference>
                  <el-button link type="primary" size="small">查看详情</el-button>
                </template>
                <el-table :data="previewData.new_meters" max-height="300" size="small">
                  <el-table-column prop="meter_no" label="编号" width="100" />
                  <el-table-column prop="community" label="小区" width="100" />
                  <el-table-column prop="location" label="位置" />
                  <el-table-column prop="type" label="类型" width="80" />
                </el-table>
              </el-popover>
            </div>
          </el-alert>
        </div>

        <el-table :data="previewData.records" max-height="400" border style="width: 100%" size="small">
          <el-table-column prop="row_num" label="行号" width="60" align="center" />
          <el-table-column prop="meter_no" label="电表编号" width="100" />
          <el-table-column prop="community_name" label="小区" width="100" />
          <el-table-column prop="location" label="用电地址" width="150" show-overflow-tooltip />
          <el-table-column prop="record_date" label="日期" width="100" />
          <el-table-column prop="consumption" label="电量(kWh)" width="90" align="right">
            <template #default="{ row }">
              {{ row.consumption?.toFixed(2) || '-' }}
            </template>
          </el-table-column>
          <el-table-column prop="amount" label="金额(元)" width="90" align="right">
            <template #default="{ row }">
              {{ row.amount?.toFixed(2) || '-' }}
            </template>
          </el-table-column>
          <el-table-column label="状态" width="70" align="center">
            <template #default="{ row }">
              <el-tag :type="row.valid ? 'success' : 'danger'" size="small">
                {{ row.valid ? '有效' : '无效' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="errors" label="错误信息" min-width="180">
            <template #default="{ row }">
              <div v-if="row.errors && row.errors.length > 0" style="color: #f56c6c; font-size: 12px">
                <div v-for="(err, idx) in row.errors" :key="idx">{{ err }}</div>
              </div>
              <span v-else style="color: #67c23a; font-size: 12px">验证通过</span>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- Step 3: 导入完成 -->
      <div v-if="importStep === 2">
        <el-result
          :icon="importResult.success >= importResult.failed ? 'success' : 'warning'"
          :title="importResult.success >= importResult.failed ? '导入成功！' : '部分导入失败'"
        >
          <template #sub-title>
            <p>成功导入：{{ importResult.success }} 条用电记录</p>
            <p v-if="importResult.skipped > 0" style="color: #909399">
              跳过重复：{{ importResult.skipped }} 条
            </p>
            <p v-if="importResult.failed > 0" style="color: #f56c6c">失败：{{ importResult.failed }} 条</p>
            <p v-if="importResult.meters_created > 0" style="color: #67c23a">
              新建电表：{{ importResult.meters_created }} 个
            </p>
            <p v-if="importResult.communities_created > 0" style="color: #67c23a">
              新建小区：{{ importResult.communities_created }} 个
            </p>
          </template>
          <template #extra>
            <div v-if="importResult.errors && importResult.errors.length > 0" style="max-height: 200px; overflow-y: auto; text-align: left">
              <el-alert type="error" :closable="false" style="margin-top: 20px">
                <template #title>错误详情</template>
                <div v-for="(err, idx) in importResult.errors" :key="idx">
                  {{ err }}
                </div>
              </el-alert>
            </div>
          </template>
        </el-result>
      </div>

      <template #footer>
        <div v-if="importStep === 0">
          <el-button @click="importDialogVisible = false">取消</el-button>
          <el-button type="primary" @click="handlePreviewImport" :loading="uploadLoading">
            下一步：预览数据
          </el-button>
        </div>
        <div v-if="importStep === 1">
          <el-button @click="importStep = 0">上一步</el-button>
          <el-button type="primary" @click="handleConfirmImport" :loading="importLoading" :disabled="previewData.valid === 0">
            确认导入 ({{ previewData.valid }}条)
          </el-button>
        </div>
        <div v-if="importStep === 2">
          <el-button type="primary" @click="handleImportComplete">完成</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { communityApi, meterApi, analysisApi } from '@/api'
import { Plus, Download, Upload, UploadFilled } from '@element-plus/icons-vue'
import { downloadXlsx } from '@/utils/download'

const route = useRoute()
const loading = ref(false)
const submitLoading = ref(false)
const meters = ref([])
const allMeterOptions = ref([])
const communities = ref([])
const selectedCommunity = ref(null)
const dialogVisible = ref(false)
const dialogTitle = ref('添加电表')
const isEdit = ref(false)
const editId = ref(null)
const formRef = ref(null)

// 分页
const pagination = reactive({
  page: 1,
  page_size: 20,
  total: 0
})

const emptyForm = () => ({
  meter_no: '',
  community_id: null,
  meter_type: '',
  location: '',
  description: '',
  is_active: true,
  meter_role: 'standalone',
  parent_meter_id: null,
  circuit_name: '',
  equipment_name: '',
  function_tags: [],
  area_tag: '',
  control_mode: '',
  cost_attribute: '',
  importance_level: '',
  responsible_person: '',
  maintenance_cycle: ''
})

const formData = ref(emptyForm())

const meterRoleLabel = (role) => ({
  boundary: '供电边界表',
  submeter: '下级分表',
  standalone: '独立电表'
}[role] || '独立电表')

const parentMeterOptions = computed(() => allMeterOptions.value.filter(item => (
  item.community_id === formData.value.community_id &&
  item.id !== editId.value &&
  item.meter_role !== 'submeter'
)))

const rules = {
  meter_no: [{ required: true, message: '请输入电表编号', trigger: 'blur' }],
  community_id: [{ required: true, message: '请选择小区', trigger: 'change' }],
  meter_type: [{ required: true, message: '请选择电表类型', trigger: 'change' }]
}

// Excel导入相关
const importDialogVisible = ref(false)
const importStep = ref(0)
const uploadRef = ref(null)
const uploadLoading = ref(false)
const importLoading = ref(false)
const uploadedFile = ref(null)
const importFormData = ref({ community_name: '' })
const powerMappingFields = [
  { key: 'meter_no', label: '电表编号', required: true },
  { key: 'community_name', label: '小区名称', required: false },
  { key: 'record_month', label: '费用月份', required: true },
  { key: 'consumption', label: '用电量', required: true },
  { key: 'amount', label: '电费金额', required: true },
  { key: 'location', label: '电表位置', required: false },
  { key: 'previous_reading', label: '上期示数', required: false },
  { key: 'current_reading', label: '本期示数', required: false },
  { key: 'multiplier', label: '倍率', required: false },
  { key: 'billing_start', label: '计费开始', required: false },
  { key: 'billing_end', label: '计费结束', required: false },
  { key: 'peak_consumption', label: '峰期电量', required: false },
  { key: 'valley_consumption', label: '谷期电量', required: false }
]
const mappingState = ref({ required: false, columns: [], fields: {}, selectedSheet: '' })
const previewData = ref({
  total: 0, valid: 0, invalid: 0,
  new_communities: [], new_meters: [],
  records: [], batch_id: '', community_name: ''
})
const importResult = ref({
  success: 0, failed: 0,
  meters_created: 0, communities_created: 0, errors: []
})

const loadCommunities = async () => {
  try {
    const result = await communityApi.list({ page_size: 200 })
    if (result.success) communities.value = result.data
  } catch (error) {
    console.error('加载小区列表失败:', error)
  }
}

const loadData = async () => {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      page_size: pagination.page_size,
      ...(selectedCommunity.value ? { community_id: selectedCommunity.value } : {})
    }
    const result = await meterApi.list(params)
    if (result.success) {
      meters.value = result.data
      if (result.pagination) pagination.total = result.pagination.total
    }
  } catch (error) {
    ElMessage.error('加载数据失败')
  } finally {
    loading.value = false
  }
}

const loadMeterOptions = async () => {
  try {
    const result = await meterApi.options()
    if (result.success) allMeterOptions.value = result.data
  } catch (error) {
    console.error('加载电表拓扑选项失败:', error)
  }
}

const handleFormCommunityChange = () => {
  if (!parentMeterOptions.value.some(item => item.id === formData.value.parent_meter_id)) {
    formData.value.parent_meter_id = null
  }
}

const handleRoleChange = (role) => {
  if (role === 'boundary' || role === 'standalone') {
    formData.value.parent_meter_id = null
  }
}

const showAddDialog = () => {
  isEdit.value = false
  dialogTitle.value = '添加电表'
  formData.value = emptyForm()
  dialogVisible.value = true
}

const showEditDialog = (row) => {
  isEdit.value = true
  editId.value = row.id
  dialogTitle.value = `编辑电表 · ${row.meter_no}`
  // function_tags 从后端返回的已经是数组，直接使用
  formData.value = {
    ...row,
    function_tags: Array.isArray(row.function_tags) ? [...row.function_tags] : []
  }
  dialogVisible.value = true
}

const handleSubmit = async () => {
  try {
    await formRef.value.validate()
  } catch {
    return
  }
  submitLoading.value = true
  try {
    let result
    const submitData = {
      ...formData.value,
      // function_tags 保持数组，后端兼容处理
    }
    if (isEdit.value) {
      result = await meterApi.update(editId.value, submitData)
    } else {
      result = await meterApi.create({
        ...submitData,
        function_tags: submitData.function_tags.join(',')
      })
    }

    if (result.success) {
      ElMessage.success(result.message || '操作成功')
      dialogVisible.value = false
      await Promise.all([loadData(), loadMeterOptions()])
    } else {
      ElMessage.error(result.message || '操作失败')
    }
  } catch (error) {
    ElMessage.error('操作失败')
  } finally {
    submitLoading.value = false
  }
}

// 快捷切换启用/停用
const handleToggleActive = async (row) => {
  try {
    const result = await meterApi.toggle(row.id)
    if (result.success) {
      row.is_active = result.is_active   // 直接更新行数据，无需刷新整张表
      ElMessage.success(result.message)
    } else {
      ElMessage.error(result.message || '操作失败')
    }
  } catch (error) {
    ElMessage.error('操作失败')
  }
}

const handleDelete = async (id) => {
  try {
    const result = await meterApi.delete(id)
    if (result.success) {
      ElMessage.success('删除成功')
      await Promise.all([loadData(), loadMeterOptions()])
    } else {
      ElMessage.error(result.message || '删除失败')
    }
  } catch (error) {
    ElMessage.error('删除失败')
  }
}

// Excel导入功能
const downloadTemplate = async () => {
  try {
    const response = await analysisApi.downloadTemplate()
    await downloadXlsx(response, '用电数据导入模板.xlsx')
    ElMessage.success('已开始下载 Excel 模板，请在浏览器下载列表中打开')
  } catch (error) {
    ElMessage.error(error.message || '模板下载失败')
  }
}

const showImportDialog = () => {
  importStep.value = 0
  uploadedFile.value = null
  importFormData.value = {
    community_name: communities.value.find(item => item.id === selectedCommunity.value)?.name || ''
  }
  mappingState.value = { required: false, columns: [], fields: {}, selectedSheet: '' }
  previewData.value = { total: 0, valid: 0, invalid: 0, new_communities: [], new_meters: [], records: [], batch_id: '', community_name: '' }
  importResult.value = { success: 0, failed: 0, meters_created: 0, communities_created: 0, errors: [] }
  importDialogVisible.value = true
}

const handleFileChange = (file) => {
  uploadedFile.value = file.raw
  mappingState.value = { required: false, columns: [], fields: {}, selectedSheet: '' }
}

const handlePreviewImport = async () => {
  if (!uploadedFile.value) { ElMessage.warning('请先选择文件'); return }
  uploadLoading.value = true
  try {
    const formDataObj = new FormData()
    formDataObj.append('file', uploadedFile.value)
    if (importFormData.value.community_name) {
      formDataObj.append('community_name', importFormData.value.community_name.trim())
    }
    if (mappingState.value.required) {
      formDataObj.append('mapping', JSON.stringify(mappingState.value.fields))
      if (mappingState.value.selectedSheet) formDataObj.append('sheet_name', mappingState.value.selectedSheet)
    }
    const result = await analysisApi.previewImport(formDataObj)
    if (result.success) {
      mappingState.value.required = false
      previewData.value = result.data
      previewData.value.community_name = importFormData.value.community_name || result.data.multi_sheet_info?.community_name || ''
      importStep.value = 1
      result.data.invalid > 0 ? ElMessage.warning(`有${result.data.invalid}条无效数据，请检查`) : ElMessage.success('数据验证通过，可以导入')
    } else if (result.mapping_required) {
      mappingState.value = {
        required: true,
        columns: result.data?.columns || [],
        fields: { ...(result.data?.suggested_mapping || {}) },
        selectedSheet: result.data?.selected_sheet || ''
      }
      ElMessage.warning('请确认自定义表格字段映射后再次预览')
    } else {
      ElMessage.error(result.message || '文件解析失败')
    }
  } catch (error) {
    ElMessage.error('文件上传失败')
  } finally {
    uploadLoading.value = false
  }
}

const handleConfirmImport = async () => {
  const validRecords = previewData.value.records.filter(r => r.valid)
  if (validRecords.length === 0) { ElMessage.warning('没有有效数据可导入'); return }
  if (!previewData.value.batch_id) { ElMessage.error('导入批次已失效，请重新上传'); return }
  importLoading.value = true
  try {
    const result = await analysisApi.confirmImport({ batch_id: previewData.value.batch_id })
    if (result.success) {
      importResult.value = result.results || result.data || { success: validRecords.length, failed: 0, meters_created: 0, communities_created: 0, errors: [] }
      importStep.value = 2
      !importResult.value.failed || importResult.value.failed === 0 ? ElMessage.success('全部导入成功') : ElMessage.warning('部分导入失败，请查看详情')
    } else {
      ElMessage.error(result.message || '导入失败')
    }
  } catch (error) {
    ElMessage.error('导入失败')
  } finally {
    importLoading.value = false
  }
}

const handleImportComplete = () => {
  importDialogVisible.value = false
  loadCommunities()
  loadData()
  loadMeterOptions()
}

onMounted(async () => {
  await loadCommunities()
  const requestedCommunity = Number(route.query.community_id)
  if (communities.value.some(item => item.id === requestedCommunity)) {
    selectedCommunity.value = requestedCommunity
  }
  await Promise.all([loadData(), loadMeterOptions()])
  if (route.query.open_import === 'power') showImportDialog()
})
</script>

<style scoped>
.meter-page {
  padding: 20px;
}
.expand-labels {
  padding: 12px 50px;
  background: #fafafa;
}
</style>
