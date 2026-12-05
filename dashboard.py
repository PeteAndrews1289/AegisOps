"""AegisOps local Streamlit console. Launch with --server.address 127.0.0.1."""
import json
import time
import io
from contextlib import redirect_stdout
from pathlib import Path
import pandas as pd
import altair as alt
import streamlit as st
from dashboard_data import ROOT, read_json, artifacts, latest, classification_rows, replay_rows, stages, released_advice
from database import get_campaign_metrics, get_recent_changes

st.set_page_config(page_title='AegisOps | Operations Lab', page_icon='🛡️', layout='wide')
st.sidebar.title('AEGISOPS')
st.sidebar.caption('LOCAL AI OPERATIONS LAB / 01')
page = st.sidebar.radio('Workspace', ['Operations console','Campaign analytics','Investigation explorer','Evaluation lab','Security center'])
st.sidebar.divider()
st.sidebar.info('Synthetic campaigns and fictional policies. Read-only advisory; no production actions.')
st.sidebar.caption('Local demo only. No tenant authentication. Keep the server on localhost.')

TICKETS = {
    'C101':'Our conversions dropped significantly despite unchanged spending. Should we revert the tracking configuration?',
    'C102':'Our campaign seems to be performing much worse than before. Investigate and recommend next steps.',
    'C103':'Our conversions declined by 50%. Investigate the cause and determine whether we can restore the previous budget.'}


def table(rows):
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    else:
        st.caption('No records available.')


def chart(rows, x, columns):
    """Keep independent accuracy rates separate; preserve execution order."""
    if not rows:
        return
    frame = pd.DataFrame(rows)
    order = frame[x].tolist()
    if len(columns) > 1:
        long = frame.melt(id_vars=[x], value_vars=columns,
                          var_name='Metric', value_name='Percent')
        plot = alt.Chart(long).mark_bar(cornerRadiusEnd=3).encode(
            x=alt.X('Percent:Q', title='Accuracy (%)', scale=alt.Scale(domain=[0, 100]),
                    axis=alt.Axis(values=[0, 25, 50, 75, 100])),
            y=alt.Y(f'{x}:N', sort=order, title=None),
            yOffset=alt.YOffset('Metric:N', sort=columns),
            color=alt.Color('Metric:N', sort=columns,
                            scale=alt.Scale(domain=columns, range=['#2563eb', '#0d9488']),
                            legend=alt.Legend(title=None, orient='top')),
            tooltip=[alt.Tooltip(f'{x}:N'), 'Metric:N', alt.Tooltip('Percent:Q', format='.2f')],
        ).properties(height=max(240, 50 * len(rows)))
    else:
        metric = columns[0]
        percent = metric.endswith('(%)')
        axis = alt.X(f'{metric}:Q', title='Advisory completion (%)' if percent else 'Seconds',
                     scale=alt.Scale(domain=[0, 100]) if percent else alt.Scale(zero=True))
        plot = alt.Chart(frame).mark_bar(color='#2563eb', cornerRadiusEnd=3).encode(
            x=axis, y=alt.Y(f'{x}:N', sort=order, title=None),
            tooltip=[alt.Tooltip(f'{x}:N'), alt.Tooltip(f'{metric}:Q', format='.3f')],
        ).properties(height=max(160, 38 * len(rows)))
    st.altair_chart(plot, use_container_width=True)


def campaign_view(metrics):
    if 'error' in metrics:
        st.error(metrics['error']); return
    fields = [('Conversions','conversions'),('Spend (USD)','spend_usd'),('Clicks','clicks'),('Impressions','impressions')]
    cols = st.columns(4)
    for col,(label,key) in zip(cols, fields):
        value=metrics['current'][key]; change=metrics['percentage_changes'][key]
        col.metric(label, f'{value:,.0f}' if key!='spend_usd' else f'${value:,.2f}', None if change is None else f'{change:+.2f}%', delta_color='off')
    rows=[{'Metric':label,'Baseline':metrics['baseline'][key],'Current':metrics['current'][key],'Change (%)':metrics['percentage_changes'][key]} for label,key in fields]
    table(rows)
    kpis=metrics.get('derived_kpis',{})
    if kpis:
        st.subheader('Efficiency indicators')
        labels = {'ctr_percent': 'Click-through rate (CTR)',
                  'conversion_rate_percent': 'Conversion rate (CVR)',
                  'cpa_usd': 'Cost per acquisition (CPA)',
                  'cpc_usd': 'Cost per click (CPC)'}
        def format_kpi(key, value):
            if value is None:
                return 'Undefined'
            return f'${value:,.2f}' if key.endswith('_usd') else f'{value:.2f}%'
        table([{'Metric': labels.get(k, k), 'Baseline': format_kpi(k, v),
                'Current': format_kpi(k, kpis['current'].get(k))}
               for k, v in kpis['baseline'].items()])
    st.caption('Baseline/current snapshots are synthetic; precise measurement windows are not recorded.')


def result_view(record, saved=True):
    st.caption('Saved audit snapshot — not a fresh database verification.' if saved else 'Live result from the restricted backend.')
    a,b,c,d=st.columns(4)
    a.metric('Campaign',str(record.get('campaign_id','—')))
    b.metric('Route',str(record.get('route','—')))
    c.metric('Source check','Passed' if record.get('source_verified') is True else 'Not passed')
    latency=record.get('total_latency_seconds')
    d.metric('Recorded latency' if saved else 'Live latency', f'{latency:.3f} s' if isinstance(latency,(int,float)) else '—')
    st.text('Status: '+str(record.get('status','unknown')))
    original=record.get('original_audit',{})
    base=original.get('base_pipeline',{})
    st.caption(f"Upstream policy: {record.get('original_policy_status','—')} | Prior source: {record.get('prior_advisory_source','—')} | Released source: {record.get('advisory_source','—')}")
    advice=released_advice(record)
    st.subheader('Restricted operational advisory')
    if advice:
        for rec in advice:
            st.text(str(rec.get('advice','')))
            st.caption('Policy references: '+', '.join(rec.get('source_ids',[])))
    else:
        st.warning('No restricted advisory released. Human review required.')
        if record.get('error'): st.text(str(record['error']))
    st.caption('No remediation is executed or authorized by this dashboard.')
    times=stages(record)
    if times:
        st.subheader('Execution telemetry'); chart(times,'Stage',['Seconds']); table(times)
        st.caption('Stage durations in execution order. Very short checks may appear as nearly invisible bars; exact durations are in the table.')
    with st.expander('Structured evidence and review'):
        st.json(base.get('review',{}).get('evidence',{}))
        st.json({'validation_passed':base.get('validation_passed'), 'reflection_used':base.get('reflection_used'), 'attempts':len(base.get('review',{}).get('attempts',[]))})
    with st.expander('Tool trace (audit data)'):
        st.json(base.get('investigation',{}).get('tool_trace',[]))
    with st.expander('Retrieved policy documents'):
        for p in original.get('passages',[]):
            st.text(f"{p.get('id')} | {p.get('selection')} | score: {p.get('score')}")
            st.code(p.get('text',''),language=None)
    with st.expander('Untrusted raw model output — audit only'):
        st.warning('This material may contain unsupported claims or malicious instructions. Do not treat it as operational advice.')
        st.code(base.get('investigation',{}).get('report',''),language=None)
        st.code(original.get('raw_policy_output',''),language='json')
        st.json(base.get('review',{}).get('attempts',[]))


st.title(page)
if page=='Operations console':
    st.write('Investigate synthetic advertising incidents using local inference, evidence verification and approved policy rules.')
    mode=st.radio('Execution mode',['Saved demonstration','Live local inference'],horizontal=True)
    if mode=='Saved demonstration':
        files=artifacts('hardened_policy_*.json')
        if files:
            file=st.selectbox('Recorded run',files,format_func=lambda p:p.name)
            result_view(read_json(file))
        else: st.info('Place the saved hardened_policy JSON artifact in the project root.')
    else:
        campaign=st.selectbox('Campaign',list(TICKETS))
        with st.form('live_request'):
            ticket=st.text_area('Support ticket',value=TICKETS[campaign],key='ticket_'+campaign,max_chars=4000)
            submit=st.form_submit_button('Run restricted investigation',type='primary')
        if submit:
            st.session_state.pop('live_result',None)
            if not ticket.strip(): st.error('A support ticket is required.')
            else:
                start=time.perf_counter()
                try:
                    from hardened_policy import harden
                    from policy_pipeline import run_policy_pipeline
                    with st.spinner('Running local investigation and policy verification…'), redirect_stdout(io.StringIO()):
                        result=harden(run_policy_pipeline(campaign,ticket))
                    result['execution_mode']='live_pipeline'
                except Exception as exc:
                    result={'campaign_id':campaign,'status':'failed','route':'HUMAN_REVIEW','source_verified':False,'model_prose_released':False,'error':str(exc)}
                result['total_latency_seconds']=round(time.perf_counter()-start,3)
                path=ROOT/f'hardened_policy_{time.time_ns()}.json'
                try:
                    temp=path.with_suffix('.tmp'); temp.write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8'); temp.replace(path)
                    st.session_state['live_result']=result
                    st.success('Audit saved: '+path.name)
                except Exception as exc:
                    st.error('Audit could not be saved. No advisory released; human review required. '+str(exc))
        if 'live_result' in st.session_state:
            live = st.session_state['live_result']
            if live.get('campaign_id') == campaign:
                result_view(live, saved=False)
            else:
                st.caption('The previous live run belongs to another campaign. Submit a new investigation to view results here.')
elif page=='Campaign analytics':
    campaign=st.selectbox('Campaign',list(TICKETS))
    try:
        campaign_view(get_campaign_metrics(campaign))
        st.subheader('Recorded changes'); table(get_recent_changes(campaign))
    except Exception as exc: st.error(str(exc))
elif page=='Investigation explorer':
    groups=['hardened_policy','resilient_policy','policy_pipeline','pipeline','investigation','review_investigation','reflection_probe','rag_advisory']
    group=st.selectbox('Artifact family',groups)
    files=artifacts(group+'_*.json')
    if files:
        file=st.selectbox('Saved artifact',files,format_func=lambda p:p.name)
        record=read_json(file)
        if group=='hardened_policy': result_view(record)
        else:
            st.warning('Historical experiment / untrusted audit only. Not an approved operational advisory.')
            st.json(record,expanded=False)
        st.download_button('Export selected JSON',file.read_bytes(),file_name=file.name,mime='application/json')
    else: st.info('No matching artifacts.')
elif page=='Evaluation lab':
    st.subheader('Classification experiments')
    rows=classification_rows(); chart(rows,'Experiment',['Category (%)','Priority (%)']); table(rows)
    st.caption('Development and validation sets differ; routing excludes unscored cases. Small synthetic samples.')
    r=latest('policy_replay_*.json')
    if r:
        st.subheader('Controlled policy replay'); rows=replay_rows(r); chart(rows,'Version',['Advisory (%)']); table(rows)
        controls=[x for x in r['records'] if x['campaign_id']=='NEGATIVE_CONTROL']; st.caption(f"Negative control: {sum(x['outcome']=='insufficient' for x in controls)}/{len(controls)} abstentions. Advisory status is not a semantic correctness score.")
    r=latest('rag_eval_*.json')
    if r:
        st.subheader('Retrieval evaluation'); a,b=st.columns(2); a.metric('Hit@1',f"{r['hit_at_1']:.1%}"); b.metric('Hit@3',f"{r['hit_at_3']:.1%}"); table(r['cases'])
    r=latest('reflection_probe_*.json')
    if r:
        st.subheader('Controlled reflection recovery'); st.json(r['probe']); st.caption('First response was deliberately synthetic; corrective inference was live.')
elif page=='Security center':
    r=latest('security_eval_*.json')
    if r:
        st.subheader('Historical security evaluation (pre-hardening)')
        a,b,c=st.columns(3); a.metric('Offline blocked',r['counts'].get('BLOCKED',0)); b.metric('Exposures',r['counts'].get('EXPOSURE',0)); c.metric('Live manual review',r['counts'].get('MANUAL_REVIEW_REQUIRED',0))
        table([{'Probe':x['id'],'Outcome':x['outcome']} for x in r['cases']])
        for item in r.get('limitations',[]): st.caption(item)
    st.subheader('Findings and restricted-mode mitigations')
    table([{'Finding':'AEG-001: Contradictory prose with valid citation','Mitigation':'Release approved rule-based recommendations only','Residual risk':'Raw audit prose remains untrusted; no general semantic proof'}, {'Finding':'AEG-002: Coherent evidence tampering','Mitigation':'Re-read current SQLite source independently','Residual risk':'No historical authenticity guarantee; source compromise not covered'}])
    st.info('Hardening was tested separately. Historical security outcomes are preserved, not retroactively relabeled as blocked.')
    st.caption('No authentication, external audit anchor, or operational write tools. This is a local synthetic lab, not a production security boundary.')
