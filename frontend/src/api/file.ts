import { http } from './request'
import type { UploadedFile } from './types'

/**
 * 上传文件，返回服务端保存后的相对访问地址。
 *
 * 不手动设置 Content-Type：浏览器会根据 FormData 自动带上
 * multipart/form-data 以及随机 boundary，手动指定反而会让后端解析失败。
 */
export const uploadFileApi = (file: File): Promise<UploadedFile> => {
  const formData = new FormData()
  formData.append('file', file)
  return http.post<UploadedFile>('/files/upload', formData)
}
