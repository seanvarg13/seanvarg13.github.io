from t8 import *
_c=[k for k in ["C_gb","C_pu","C_k","C_bb","C_whf","C_strk","C_hh","C_brl","C_ev","C_evfb","C_fbv","C_siera","a","a2","mlb0","lp","l3","mi","rs","rl","ms"]+["O_"+c for c in COMP]+["po"+c for c in("SO","BB","HR")]+["pn"+c for c in COMP] if k in list(qn)]
_n=["h_gb","g_hr","g_gb","g_k","g_bb","g_st","g_gss","g_bf","g_in","o_A","o_RM","v_v","v_ivb","v_fbu","v_si","v_rz","v_npt","c_v","l_dv"]
_m=[f"b1_{k}" for k in("whf","stk","fb","gb","ld","pu","hrf","k","bb","hr","bab","er")]+[f"b2_{k}" for k in("whf","stk","gb","fb","k","bb","hr","hrf","er")]+[f"b3_{k}" for k in("gb","fb","k","bb","hr")]+["q1_k","q1_bb","q1_hr","q1_fb","q1_gb","d_nl","d_dif","t_def","e_gmli"]
Xn=np.c_[Q0[:,[list(qn).index(k) for k in _c]],XN[:,[NN.index(k) for k in _n]],X2[:,[N2.index(k) for k in _m]]]

# home runs: their own short list
hm_=[j for j,n in enumerate(qn) if n in("C_gb","C_pu","C_k","C_whf","C_hh","C_brl","C_ev","C_evfb","C_fbv","C_siera","M_gb","M_brl","M_evfb","a","a2","mlb0","lp","l3","mi","O_HR","O_SO","O_BB","rs","rl")]
Xh=np.c_[Q0[:,hm_],XN[:,[NN.index(k) for k in("h_gb","g_hr","g_gb","g_k","g_gss","o_A","v_v","v_ivb","v_fbu","v_si","v_rz")]],X2[:,[j for j,n in enumerate(N2) if n in("b1_fb","b1_gb","b1_pu","b1_hrf","b1_hr","b1_ld","b2_fb","b2_gb","b2_hr","b2_hrf","b3_fb","b3_gb","b3_hr","q1_fb","q1_hr")]]]
