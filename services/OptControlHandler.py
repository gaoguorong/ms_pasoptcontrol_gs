from utils.system import run_system_cmd
from utils.config import read_conf_file_ext

from conf.logging_config import setup_logger

logger = setup_logger()

class OptControlHandler:
    def __init__(self, appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home, map_confpar):
        self.appid = appid
        self.tradeid = tradeid
        self.prd_num = prd_num
        self.topic = topic
        self.las_ctrl_info_flnm = las_ctrl_info_flnm
        self.qrtp_home = qrtp_home
        self.map_confpar = map_confpar
    
    def handle_message(self, msg_topic, message):
        logger.info(f"收到消息: topic={msg_topic}, message={message}")
        
        msg_list = message.split("#")
        if len(msg_list) < 2:
            logger.error("消息格式错误")
            return
        
        msg_appid = int(msg_list[0])
        ctrltype = int(msg_list[1])
        
        if len(msg_list) >= 3:
            self.tradeid = int(msg_list[2])
        if len(msg_list) >= 4:
            self.prd_num = int(msg_list[3])
        
        self.handle_ctrltype(ctrltype, msg_appid)
    
    def handle_ctrltype(self, ctrltype, msg_appid):
        if ctrltype == 201:
            self.handle_201(msg_appid)
        elif ctrltype == 202:
            self.handle_202(msg_appid)
        elif ctrltype == 203:
            self.handle_203(msg_appid)
        elif ctrltype == 204:
            self.handle_204(msg_appid)
        elif ctrltype == 205:
            self.handle_205(msg_appid)
        elif ctrltype == 206:
            self.handle_206(msg_appid)
        else:
            logger.error(f"未知的ctrltype: {ctrltype}")
    
    def handle_201(self, msg_appid):
        logger.info("$$$$$$$ enter 201 $$$$$$$$")
        logger.info(f"--------- appid ---------{msg_appid}")
        logger.info(f"########  topic ########{self.topic}")
        logger.info(f"--------- tradeid ---------{self.tradeid}")
        
        cmd = "gz53_UDP_Ctl.sh StartNewLoopFromDataCreate"
        run_system_cmd(cmd)
        
        cmd = f"/home/qrtp/gc/anaconda3/envs/py310/bin/python /home/qrtp/gc/gz_dev/LASCH_GS/Rtdb_IOs/getBatDataFromSCUCInputs.py --trade_id {self.tradeid} --appno {msg_appid} --prd_num {self.prd_num} >2"
        
        self.calproinfo("抽取QS文件数据写库：开始！", msg_appid)
        logger.info(f"cmdstr: {cmd}")
        run_system_cmd(cmd)
        
        self.calproinfo("抽取QS文件数据写库：完成！", msg_appid)
        
        self.dataPrepairFromRealDb(self.tradeid, msg_appid)
        
        self.calproinfo("DASCUC 数据准备：开始！", msg_appid)
        cmd = "gz53_UDP_Ctl.sh DataPrepare"
        run_system_cmd(cmd)
        self.calproinfo("DASCUC 数据准备：完成！", msg_appid)
    
    def handle_202(self, msg_appid):
        self.calproinfo("前瞻调度场景生成：开始！", msg_appid)
        cmd = "gz53_UDP_Ctl.sh ScnGeneration"
        run_system_cmd(cmd)
        self.calproinfo("前瞻调度场景生成：完成！", msg_appid)
        
        # self.calproinfo("前瞻多场景推演：开始！", msg_appid)
        # cmd = "gz53_UDP_Ctl.sh MultiScnSimulation"
        # run_system_cmd(cmd)
        # self.calproinfo("前瞻多场景推演：完成！", msg_appid)
        #
        # self.calproinfo("前瞻平衡分析预警：开始！", msg_appid)
        # cmd = "gz53_UDP_Ctl.sh BalanceAnalysis"
        # run_system_cmd(cmd)
        # self.calproinfo("前瞻平衡分析预警：完成！", msg_appid)
    
    def handle_203(self, msg_appid):
        self.calproinfo("前瞻平衡分析预警：开始！", msg_appid)
        cmd = "gz53_UDP_Ctl.sh BalanceAnalysis"
        run_system_cmd(cmd)
        self.calproinfo("前瞻平衡分析预警：完成！", msg_appid)
    
    def handle_204(self, msg_appid):
        self.calproinfo("前瞻多场景推演：开始！", msg_appid)
        cmd = "gz53_UDP_Ctl.sh MultiScnSimulation"
        run_system_cmd(cmd)
        self.calproinfo("前瞻多场景推演：完成！", msg_appid)
    
    def handle_205(self, msg_appid):
        self.calproinfo("前瞻随机优化计算：开始！", msg_appid)
        cmd = "gz53_UDP_Ctl.sh Optimization"
        run_system_cmd(cmd)
        self.calproinfo("前瞻随机优化计算：完成！", msg_appid)
    
    def handle_206(self, msg_appid):
        datacalappnm = self.map_confpar.get("datacalappnm", "")
        datacalfamnm = self.map_confpar.get("datacalfamnm", "")
        multidatacalsecpath = self.map_confpar.get("multidatacalsecpath", "")
        dataprepair_dir = self.map_confpar.get("dataprepair_dir", "")
        
        cmd = (f"pas_optscuccheck.multiproc --appnm {datacalappnm} --famnm {datacalfamnm} "
               f"--secpath {multidatacalsecpath} --appno {msg_appid} --outputdir {dataprepair_dir} "
               f"--inputdir {dataprepair_dir} --runmode manage --iterno 1")
        run_system_cmd(cmd)
        
        self.calproinfo("安全校核计算：完成！", msg_appid)
        
        cmd = "gz53_UDP_Ctl.sh SecurityCheck2CtlInfo"
        run_system_cmd(cmd)
    
    def calproinfo(self, msg, appid):
        logger.info(f"[INFO] {msg}")
    
    def dataPrepairFromRealDb(self, tradeid, appid):
        logger.info("数据准备开始...")
        
        dataprepair_dir = self.map_confpar.get("dataprepair_dir", "")
        dataprepair_conf_dir = self.map_confpar.get("dataprepair_conf_dir", "")
        
        cmd = f"rm -r {dataprepair_dir};mkdir {dataprepair_dir}"
        run_system_cmd(cmd)
        
        cmd = (f"pas_optdataprepair --appno {appid} --ctx 1 --outputdir {dataprepair_dir} "
               f"--tradeseq {tradeid} --cfgfile {dataprepair_conf_dir}/realdb_to_csv_cfg.ini "
               f"--grouplabel dbfiles --fldcfgfile {dataprepair_conf_dir}/tablefieldinfo_export_cfg.ini "
               f"--fldgrouplabel tables")
        run_system_cmd(cmd)
        
        logger.info("数据准备完成!")