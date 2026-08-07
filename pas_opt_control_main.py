import sys
import os
import time
import argparse

from utils.config import read_conf_file_ext
from utils.system import run_system_cmd
from utils.time_utils import (
    string_to_time_t,
    timmer_loop,
    timmer_loop_realtime,
    get_rt_tradeid,
    check_trade_seq_status,
    check_module_status,
    get_cur_trd_seq
)
from services.OptControlHandler import OptControlHandler
from message_bus import create_message_bus, MessageBusConfig


from conf.logging_config import setup_logger

logger = setup_logger()

def dataPrepairFromRealDb(tradeid, appid, topic, map_confpar):
    logger.info("数据准备开始...")
    
    dataprepair_dir = map_confpar.get("dataprepair_dir", "")
    dataprepair_conf_dir = map_confpar.get("dataprepair_conf_dir", "")
    
    cmd = f"rm -r {dataprepair_dir};mkdir {dataprepair_dir}"
    run_system_cmd(cmd)
    
    cmd = (f"pas_optdataprepair --appno {appid} --ctx 1 --outputdir {dataprepair_dir} "
           f"--tradeseq {tradeid} --cfgfile {dataprepair_conf_dir}/realdb_to_csv_cfg.ini "
           f"--grouplabel dbfiles --fldcfgfile {dataprepair_conf_dir}/tablefieldinfo_export_cfg.ini "
           f"--fldgrouplabel tables")
    run_system_cmd(cmd)
    
    logger.info("数据准备完成!")

def run_opt_full_loops_ai_gz(tradeid, appid, iter_num, topic, las_ctrl_info_flnm, prd_num, qrtp_home):
    logger.info("#### begin start run_opt_full_loops_ext ####")
    
    conffile_inner = os.path.join(qrtp_home, 'conf', 'pasaiopt_extend.conf')
    map_confpar_inner = read_conf_file_ext(conffile_inner, appid)
    
    cmd = f"gz53_UDP_Ctl.sh StartNewLoopFromDataCreate {tradeid}"
    run_system_cmd(cmd)
    
    if prd_num == 16:
        cmd = f"/home/qrtp/gc/anaconda3/envs/py310/bin/python /home/qrtp/gc/gz_dev/LASCH_GS/Rtdb_IOs/getBatDataFromSCUCInputs.py --trade_id {tradeid} --appno {appid} --prd_num {prd_num} >2"
    elif prd_num == 24:
        cmd = f"/home/qrtp/gc/anaconda3/envs/py310/bin/python /home/qrtp/gc/gz_dev/LASCH_GS/Rtdb_IOs/getBatDataFromSCUCInputs_nhours.py --trade_id {tradeid} --appno {appid} --prd_num {prd_num} >2"
    else:
        logger.info(f"your prd_num may be error: {prd_num}")
    
    logger.info("抽取QS文件数据写库：开始！")
    run_system_cmd(cmd)
    logger.info("抽取QS文件数据写库：完成！")
    
    logger.info("DASCUC 数据准备：开始！")
    cmd = "gz53_UDP_Ctl.sh DataPrepare"
    run_system_cmd(cmd)
    logger.info("DASCUC 数据准备：完成！")
    modulename = "DataPrepare"
    while True:
        module_status = check_module_status(las_ctrl_info_flnm, modulename)
        logger.info(f"module status checked, module dataprepare: {module_status}")
        if module_status == 1 or module_status == 3:
            logger.info("data prepare finished!")
            break
        time.sleep(2)
    
    logger.info("前瞻调度场景生成：开始！")
    cmd = "gz53_UDP_Ctl.sh ScnGeneration"
    run_system_cmd(cmd)
    modulename = "ScnGeneration"
    while True:
        module_status = check_module_status(las_ctrl_info_flnm, modulename)
        if module_status == 1 or module_status == 3:
            logger.info("ScnGeneration finished!")
            break
        time.sleep(2)
    logger.info("前瞻调度场景生成：完成！")
    
    logger.info("前瞻多场景推演：开始！")
    cmd = "gz53_UDP_Ctl.sh MultiScnSimulation"
    run_system_cmd(cmd)
    logger.info("前瞻多场景推演：完成！")
    modulename = "MultiScnSimulation"
    while True:
        module_status = check_module_status(las_ctrl_info_flnm, modulename)
        if module_status == 1 or module_status == 3:
            logger.info("MultiScnSimulation finished!")
            break
        time.sleep(2)
    
    logger.info("前瞻平衡分析预警：开始！")
    cmd = "gz53_UDP_Ctl.sh BalanceAnalysis"
    run_system_cmd(cmd)
    logger.info("前瞻平衡分析预警：完成！")
    modulename = "BalanceAnalysis"
    while True:
        module_status = check_module_status(las_ctrl_info_flnm, modulename)
        if module_status == 1 or module_status == 3:
            logger.info("BalanceAnalysis finished!")
            break
        time.sleep(2)
    
    logger.info("前瞻随机优化计算：开始！")
    cmd = "gz53_UDP_Ctl.sh Optimization"
    run_system_cmd(cmd)
    logger.info("前瞻随机优化计算：完成！")
    modulename = "Optimization"
    while True:
        module_status = check_module_status(las_ctrl_info_flnm, modulename)
        if module_status == 1 or module_status == 3:
            logger.info("Optimization finished!")
            break
        time.sleep(3)


def mode_4h(appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home):
    iter_num = 1
    cmd = "gz53_UDP_Ctl.sh CaseChangeCheck"
    run_system_cmd(cmd)
    
    logger.info(f"cur trdseq: {tradeid}")
    cmd = f"gz53_UDP_Ctl.sh CreateTradeSeq {tradeid}"
    run_system_cmd(cmd)
    
    str_trade = str(tradeid)
    str_start_time = str_trade[:-2]
    logger.info(f"str_start_time: {str_start_time}")
    
    format_str = "%Y%m%d%H%M%S"
    time_start = string_to_time_t(str_start_time, format_str)
    
    while True:
        str_trade_end = str(tradeid)
        str_end_time = str_trade_end[:-2]
        logger.info(f"str_end_time: {str_end_time}")
        time_end = string_to_time_t(str_end_time, format_str)
        
        seconds = time_end - time_start
        h = int(seconds / 3600)
        m = int((seconds - h * 3600) / 60)
        s = int(seconds - h * 3600 - m * 60)
        
        chartime = f"timediff: {h:02d}--{m:02d}--{s:02d}"
        logger.info(chartime)
        
        if h == 4:
            procinfo = "@@@ 4h运行模式结束,请查看前瞻调度结果 @@@"
            cmdpython = f"/home/qrtp/gc/anaconda3/envs/py310/bin/python /home/qrtp/gc/gz_dev/LASCH_GS/DmTool/ControlInfoTool.py --content '{procinfo}'"
            logger.info(f"cmdstr: {cmdpython}")
            run_system_cmd(cmdpython)
            logger.info("4h mode run over")
            break
        
        tradeseq_status = check_trade_seq_status(las_ctrl_info_flnm)
        logger.info(f"check trade status: {tradeseq_status}")
        
        if tradeseq_status == 0:
            logger.info("Current trade_seqance is waiting to run")
            timmer_loop(tradeid)
            cmd = f"gz53_UDP_Ctl.sh TradeStatus2Runing {tradeid}"
            run_system_cmd(cmd)
            logger.info("timmer over")
            continue
        elif tradeseq_status == 2:
            logger.info("Current trade_sequance is running")
        elif tradeseq_status == 1:
            logger.info("Current trade_seqance is done")
            continue
        
        run_opt_full_loops_ai_gz(tradeid, appid, iter_num, topic, las_ctrl_info_flnm, prd_num, qrtp_home)
        logger.info("前瞻调度自动运行：1 轮 完成！")
        
        cmd = f"gz53_UDP_Ctl.sh BeginNewTrdSeq {tradeid}"
        run_system_cmd(cmd)
        time.sleep(1)
        
        tradeid = get_cur_trd_seq(las_ctrl_info_flnm)
        logger.info(f"#####cur trdseq: {tradeid}")


def mode_6h(appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home):
    iter_num = 1
    cmd = "gz53_UDP_Ctl.sh CaseChangeCheck"
    run_system_cmd(cmd)
    
    logger.info(f"cur trdseq: {tradeid}")
    cmd = f"gz53_UDP_Ctl.sh CreateTradeSeq {tradeid}"
    run_system_cmd(cmd)
    
    str_trade = str(tradeid)
    str_start_time = str_trade[:-2]
    logger.info(f"str_start_time: {str_start_time}")
    
    format_str = "%Y%m%d%H%M%S"
    time_start = string_to_time_t(str_start_time, format_str)
    
    while True:
        str_trade_end = str(tradeid)
        str_end_time = str_trade_end[:-2]
        logger.info(f"str_end_time: {str_end_time}")
        time_end = string_to_time_t(str_end_time, format_str)
        
        seconds = time_end - time_start
        h = int(seconds / 3600)
        m = int((seconds - h * 3600) / 60)
        s = int(seconds - h * 3600 - m * 60)
        
        chartime = f"timediff: {h:02d}--{m:02d}--{s:02d}"
        logger.info(chartime)
        
        if h == 6:
            procinfo = "@@@ 6h运行模式结束,请查看前瞻调度结果 @@@"
            cmdpython = f"/home/qrtp/gc/anaconda3/envs/py310/bin/python /home/qrtp/gc/gz_dev/LASCH_GS/DmTool/ControlInfoTool.py --content '{procinfo}'"
            logger.info(f"cmdstr: {cmdpython}")
            run_system_cmd(cmdpython)
            logger.info("6h mode run over")
            break
        
        tradeseq_status = check_trade_seq_status(las_ctrl_info_flnm)
        logger.info(f"check trade status: {tradeseq_status}")
        
        if tradeseq_status == 0:
            logger.info("Current trade_seqance is waiting to run")
            timmer_loop(tradeid)
            cmd = f"gz53_UDP_Ctl.sh TradeStatus2Runing {tradeid}"
            run_system_cmd(cmd)
            logger.info("timmer over")
            continue
        elif tradeseq_status == 2:
            logger.info("Current trade_sequance is running")
        elif tradeseq_status == 1:
            logger.info("Current trade_seqance is done")
            continue
        
        run_opt_full_loops_ai_gz(tradeid, appid, iter_num, topic, las_ctrl_info_flnm, prd_num, qrtp_home)
        logger.info("前瞻调度自动运行：1 轮 完成！")
        
        cmd = f"gz53_UDP_Ctl.sh BeginNewTrdSeq {tradeid}"
        run_system_cmd(cmd)
        time.sleep(1)
        
        tradeid = get_cur_trd_seq(las_ctrl_info_flnm)
        logger.info(f"#####cur trdseq: {tradeid}")


def mode_auto(appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home):
    iter_num = 1
    cmd = "gz53_UDP_Ctl.sh CaseChangeCheck"
    run_system_cmd(cmd)
    
    logger.info(f"cur trdseq: {tradeid}")
    cmd = f"gz53_UDP_Ctl.sh CreateTradeSeq {tradeid}"
    run_system_cmd(cmd)
    
    while True:
        tradeseq_status = check_trade_seq_status(las_ctrl_info_flnm)
        logger.info(f"check trade status: {tradeseq_status}")
        
        if tradeseq_status == 0:
            logger.info("Current trade_seqance is waiting to run")
            timmer_loop(tradeid)
            cmd = f"gz53_UDP_Ctl.sh TradeStatus2Runing {tradeid}"
            run_system_cmd(cmd)
            logger.info("timmer over")
            continue
        elif tradeseq_status == 2:
            logger.info("Current trade_sequance is running")
        elif tradeseq_status == 1:
            logger.info("Current trade_seqance is done")
            continue
        
        run_opt_full_loops_ai_gz(tradeid, appid, iter_num, topic, las_ctrl_info_flnm, prd_num, qrtp_home)
        logger.info("前瞻调度自动运行：1 轮 完成！")
        
        cmd = f"gz53_UDP_Ctl.sh BeginNewTrdSeq {tradeid}"
        run_system_cmd(cmd)
        time.sleep(1)
        
        tradeid = get_cur_trd_seq(las_ctrl_info_flnm)
        logger.info(f"#####cur trdseq: {tradeid}")


def mode_single(appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home):
    iter_num = 1
    cmd = "gz53_UDP_Ctl.sh CaseChangeCheck"
    run_system_cmd(cmd)
    
    logger.info(f"cur trdseq: {tradeid}")
    cmd = f"gz53_UDP_Ctl.sh CreateTradeSeq {tradeid}"
    run_system_cmd(cmd)
    
    run_opt_full_loops_ai_gz(tradeid, appid, iter_num, topic, las_ctrl_info_flnm, prd_num, qrtp_home)
    logger.info("前瞻调度自动运行：1 轮 完成！")


def mode_realtime(appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home):
    iter_num = 1
    tradeid = get_rt_tradeid(tradeid)
    logger.info("start realtime mode")
    logger.info(f"cur trdseq: {tradeid}")
    
    cmd = f"gz53_UDP_Ctl.sh CreateTrdSeq {tradeid}"
    run_system_cmd(cmd)
    
    while True:
        tradeseq_status = check_trade_seq_status(las_ctrl_info_flnm)
        logger.info(f"check trade status: {tradeseq_status}")
        
        if tradeseq_status == 0:
            logger.info("Current trade_seqance is waiting to run")
            timmer_loop_realtime(tradeid)
            cmd = f"gz53_UDP_Ctl.sh TradeStatus2Runing {tradeid}"
            run_system_cmd(cmd)
            logger.info("timmer over")
            continue
        elif tradeseq_status == 2:
            logger.info("Current trade_sequance is running")
        elif tradeseq_status == 1:
            logger.info("Current trade_seqance is done")
            continue
        
        logger.info("next loop...")
        run_opt_full_loops_ai_gz(tradeid, appid, iter_num, topic, las_ctrl_info_flnm, prd_num, qrtp_home)
        logger.info("前瞻调度自动运行：1 轮 完成！")
        
        cmd = f"gz53_UDP_Ctl.sh BeginNewTrdSeq {tradeid}"
        run_system_cmd(cmd)
        time.sleep(1)
        
        tradeid = get_cur_trd_seq(las_ctrl_info_flnm)
        logger.info(f"#####cur trdseq: {tradeid}")


def mode_manual(appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home, map_confpar):
    mq_config = MessageBusConfig.from_conf_file(
        os.path.join(qrtp_home, 'conf', 'pasaiopt_extend.conf'),
        appid
    )
    
    mb = create_message_bus(mq_config)
    handler = OptControlHandler(appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home, map_confpar)
    
    try:
        mb.connect()
        mb.subscribe(topic, handler.handle_message)
    except KeyboardInterrupt:
        logger.error("停止监听")
    except Exception as e:
        logger.error(f"监听异常: {e}")
    finally:
        mb.disconnect()


def main():
    parser = argparse.ArgumentParser(description='pas_optcontrol_gs')
    parser.add_argument('-app', type=int, required=True, help='Application number')
    parser.add_argument('-mode', type=str, required=True, choices=['auto', 'manual', 'realtime', '4h', '6h', 'single'],
                        help='Run mode: auto/manual/realtime/4h/6h/single')
    parser.add_argument('-trdseq', type=int, required=True, help='Trade sequence ID (yyyymmddHHMMSS06)')
    parser.add_argument('-prd_num', type=int, default=16, choices=[8, 16, 24], help='Period number (8/16/24)')
    
    args = parser.parse_args()
    
    app_no = args.app
    appid = app_no
    tradeid = args.trdseq
    modename = args.mode
    prd_num = args.prd_num
    
    logger.info(f"trdseq: {tradeid}")
    logger.info(f"modename: {modename}")
    logger.info(f"prd_num: {prd_num}")
    
    if app_no <= 0 or tradeid <= 0:
        logger.info("Usage: pas_opt_control_main.py -app appno -mode [auto/manual/realtime/4h/6h/single] -trdseq [yyyymmddHHMMSS06] -prd_num [8/16/24]")
        return -1
    
    qrtp_home = os.path.dirname(os.path.abspath(__file__))
    logger.info(f"qrtp_home: {qrtp_home}")
    
    conffile = os.path.join(qrtp_home, 'conf', 'pasaiopt_extend.conf')
    logger.info(f"conffile: {conffile}")
    
    map_confpar = read_conf_file_ext(conffile, app_no)
    
    syscode_ai = map_confpar.get("syscode_ailash", "")
    syscode_aimms = map_confpar.get("syscode_aimms", "")
    topic = map_confpar.get("ailashtopic", "")
    
    ailasch_dir = map_confpar.get("ailasch_ctldir", "")
    ailasch_ctlinfo = map_confpar.get("ctl_info_file", "")
    trd_seq_file = map_confpar.get("trd_seq_file", "")
    las_ctrl_info_flnm = os.path.join(ailasch_dir, ailasch_ctlinfo)
    
    logger.info(f"ailasch_dir: {ailasch_dir}")
    logger.info(f"las_ctrl_info_flnm: {las_ctrl_info_flnm}")
    logger.info(f"modename: {modename}")
    
    if modename == "4h":
        mode_4h(appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home)
    elif modename == "6h":
        mode_6h(appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home)
    elif modename == "auto":
        mode_auto(appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home)
    elif modename == "single":
        mode_single(appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home)
    elif modename == "realtime":
        mode_realtime(appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home)
    elif modename == "manual":
        mode_manual(appid, tradeid, prd_num, topic, las_ctrl_info_flnm, qrtp_home, map_confpar)
    else:
        logger.info(f"Unknown mode: {modename}")
        return -1
    
    return 0


if __name__ == '__main__':
    sys.exit(main())