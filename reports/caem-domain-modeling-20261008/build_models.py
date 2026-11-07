"""Build candidate-only CAEM domain models. No wallet, secret, or network use."""
from pathlib import Path
import hashlib
import json

HERE = Path(__file__).resolve().parent
DOC = Path('C:/Sinera/SINERA-DOC')
DEPLOY = HERE.parents[1] / 'deployments/bsc-testnet-20261008'

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

# Units are proposed decompositions, not facts from an executed commercial contract.
# Each tuple: label, obligor, obligee, payer, receiver, commercial unit, gate.
DOMAINS = [
 ('01_product_procurement', 'Sản phẩm / mua hàng', 'Bên mua', 'Nhà cung cấp',
  'Người nghiệm thu được bên mua chỉ định',
  ['Ngày giao cam kết', 'Thời gian vận chuyển', 'Khoảng kiểm hàng tính từ nhận thực tế', 'Bảo hành'],
  [('Lô hàng A', 'S','B','B','S','lot', 'Chốt spec, quantity, giá, lô và người nghiệm thu'),
   ('Lô hàng B độc lập', 'S','B','B','S','lot', 'Lô B có giá trị và finality độc lập với lô A'),
   ('Khoản hoàn tiền sau trả hàng', 'S','B','S','B','payment', 'Quyết định hoàn tiền và số tiền đã được các bên có quyền chấp thuận')],
  'Không nhập ordered/received/accepted/paid thành một quantity; POD không cấp quyền completion.',
  'USDT normal acceptance'),
 ('02_api', 'API', 'Khách dùng API', 'Nhà cung cấp API', 'Người duyệt bill/meter của khách',
  ['Cửa sổ đo usage', 'Quota / rate limit', 'Ngày chốt bill', 'Thời hạn credit'],
  [('Usage window đã chốt', 'S','B','B','S','request', 'Meter có provenance, dedup, đơn giá và usage đã được duyệt'),
   ('Overage đã xác định', 'S','B','B','S','request', 'Không lấy dự báo usage làm grossValue; có chấp thuận vượt hạn mức'),
   ('SLA credit đã phê duyệt', 'S','B','S','B','payment', 'Sự cố và số credit đã xác định bởi authority hợp lệ')],
  'Rate limit, API key và metering không được ATP thực thi; credit là recovery mới.',
  'delegated seller acceptance and buyer completion'),
 ('03_services', 'Dịch vụ / freelance', 'Khách hàng', 'Nhà cung cấp dịch vụ', 'Người nghiệm thu deliverable',
  ['Lịch hẹn / not-before', 'Milestone due date', 'Cửa sổ review', 'Cửa sổ sửa lỗi'],
  [('Deliverable milestone 1', 'S','B','B','S','deliverable', 'Scope và tiêu chí nghiệm thu định lượng đủ rõ'),
   ('Deliverable milestone 2', 'S','B','B','S','deliverable', 'Milestone có independent finality; dependency do ứng dụng kiểm soát'),
   ('Change order độc lập', 'S','B','B','S','deliverable', 'Scope/giá mới được re-authorize; không revision giá trên Atom cũ')],
  'ROOT_ONLY không tạo hàng rào bắt buộc nghiệm thu; early completion và timeout vẫn tồn tại.',
  'revision accepted'),
 ('04_compute', 'Compute / cloud', 'Bên thuê compute', 'Nhà cung cấp compute', 'Người duyệt capacity/meter',
  ['Slot start/end', 'Khoảng đo GPU-hour', 'Uptime measurement window', 'Bill cutoff'],
  [('Reservation cho một slot', 'S','B','B','S','slot', 'Capacity reservation được xác nhận bên ngoài ATP'),
   ('Usage của slot đã chốt', 'S','B','B','S','GPU-hour', 'Usage exact và giá exact sau metering được duyệt'),
   ('Credit do thiếu capacity', 'S','B','S','B','payment', 'Khoản credit được chốt độc lập; không sửa finality của usage')],
  'ATP không scheduler, không khóa tài nguyên máy, không xác minh GPU-hour hay uptime.',
  'delegated seller acceptance and buyer completion'),
 ('05_construction', 'Xây dựng', 'Chủ đầu tư', 'Nhà thầu', 'Kỹ sư/chủ thể có quyền chứng nhận theo hợp đồng',
  ['Milestone date', 'Ngày chứng nhận khối lượng', 'Thời gian giữ lại', 'Defects period', 'Variation notice'],
  [('Khoản thanh toán milestone đã chứng nhận', 'B','S','B','S','payment', 'Certificate hợp lệ, net payable và retention đã tách rõ'),
   ('Release retention đã đủ điều kiện', 'B','S','B','S','payment', 'Defects/retention release được authority xác nhận và amount exact'),
   ('Variation đã phê duyệt', 'S','B','B','S','work-package', 'Variation scope/giá/lịch được ký riêng')],
  'Không escrow trước rồi coi timeout là chứng nhận khối lượng; retention không gộp vào tiền net.',
  'consensus route 1 outcome 3'),
 ('06_insurance', 'Bảo hiểm', 'Bên mua bảo hiểm / người nhận quyền lợi mẫu', 'Doanh nghiệp bảo hiểm', 'Claims authority theo hồ sơ bảo hiểm',
  ['Coverage start/end', 'Notice-of-loss deadline', 'Claim filing window', 'Claim determination date', 'Payment due date'],
  [('Premium một kỳ', 'B','S','B','S','payment', 'Policy/bên được bảo hiểm/coverage được xác lập ngoài ATP'),
   ('Chi trả claim đã được duyệt', 'S','B','S','B','payment', 'Claim hợp lệ, payee và exact payout được xác nhận'),
   ('Recovery đã được chấp thuận', 'B','S','B','S','payment', 'Nghĩa vụ recovery được xác lập riêng, không tự suy từ claim')],
  'Premium paid không chứng minh coverage; beneficiary khác policyholder cần principal riêng, không redirect refund.',
  'arbitration advance filing and bilateral refund'),
 ('07_rwa', 'RWA / tài sản tài chính', 'Nhà đầu tư', 'Bên bán / issuer', 'Registry/custodian và authority xác nhận entitlement',
  ['Record date', 'Coupon period', 'Maturity date', 'Redemption window', 'Registry settlement time'],
  [('Giá mua sau gate registry', 'S','B','B','S','asset-unit', 'Eligibility/title/registry transfer được authority bên ngoài xác nhận'),
   ('Coupon kỳ đã xác định', 'S','B','S','B','payment', 'Holder tại record date và coupon amount đã xác định'),
   ('Redemption đã chốt', 'S','B','S','B','payment', 'Registry/custody và số tiền redemption đủ điều kiện')],
  'ENTITLE_BUYER chỉ allocation ATP, không tự chuyển legal title; không giả lập DvP nhiều leg atomic.',
  'asset disposition 1'),
 ('08_subscription_saas', 'Subscription / SaaS', 'Subscriber', 'Nhà cung cấp SaaS', 'Billing/service owner được chỉ định',
  ['Calendar service period', 'Renewal notice', 'Cancellation notice', 'Billing cutoff', 'Proration basis'],
  [('Subscription kỳ n', 'S','B','B','S','period', 'Kỳ cụ thể, giá và service scope exact được authorize'),
   ('Subscription kỳ n+1', 'S','B','B','S','period', 'StandingIntent còn hiệu lực; kiểm renewal/cancellation trước materialization'),
   ('Proration/credit đã chốt', 'S','B','S','B','payment', 'Số credit exact từ điều khoản được authority chấp thuận')],
  'Không tạo toàn bộ kỳ vô hạn; delegation periodSeconds là budget window, không phải lịch subscription.',
  'revoked delegate fallback to root'),
 ('09_msa_sow', 'MSA / SOW', 'Khách hàng theo MSA', 'Nhà cung cấp theo MSA', 'SOW acceptance authority',
  ['MSA term', 'SOW milestone date', 'Acceptance review window', 'Change-order notice'],
  [('SOW-1 milestone-1', 'S','B','B','S','deliverable', 'SOW+milestone cụ thể được phê duyệt theo đúng authority'),
   ('SOW-1 milestone-2', 'S','B','B','S','deliverable', 'Gate milestone trước được ứng dụng xác minh nếu điều khoản yêu cầu'),
   ('SOW change order mới', 'S','B','B','S','deliverable', 'Material change cần ký mới; append-only lineage')],
  'MSA là khung policy/authority; không tự là một escrow Atom toàn hợp đồng.',
  'revision accepted'),
 ('10_framework_calloff', 'Framework / call-off', 'Đơn vị đặt hàng', 'Nhà cung cấp khung', 'Procurement approver và receiving authority tách biệt',
  ['Framework validity', 'Call-off issue window', 'Supplier confirmation deadline', 'Delivery window', 'Budget period'],
  [('Call-off 1 / lô 1', 'S','B','B','S','lot', 'Release order có counterparty, quantity, price và mandate đầy đủ'),
   ('Call-off 2 / lô 1', 'S','B','B','S','lot', 'Kiểm cap khung và authorization độc lập; không mặc định award'),
   ('Recovery cho call-off bị lỗi', 'S','B','S','B','payment', 'Recovery được phê duyệt; giữ nguyên receipt call-off trước')],
  'Framework cap liên nhiều root/delegate không tự được global enforcement chỉ bằng một delegation.',
  'delegated seller revision and buyer reacceptance'),
 ('11_lease_rental', 'Thuê / cho thuê', 'Bên thuê', 'Bên cho thuê', 'Người xác nhận bàn giao/trả và damages',
  ['Lease start/end', 'Rent period', 'Return due', 'Inspection after return', 'Deposit return deadline'],
  [('Tiền thuê kỳ n', 'S','B','B','S','period', 'Quyền sử dụng, kỳ và giá thuê được xác lập'),
   ('Khoản hoàn cọc đã xác định', 'S','B','S','B','payment', 'Số dư cọc cần trả được xác nhận ngoài generic ATP custody'),
   ('Khoản damages được chấp thuận', 'B','S','B','S','payment', 'Damage determination và exact amount có authority riêng')],
  'Security deposit có default refund không phù hợp ACTIVE timeout RELEASE; chưa có faithful deposit module.',
  'consensus route 1 outcome 2'),
 ('12_employment_confidentiality', 'Employment-like / confidentiality', 'Employer / client', 'Worker / contractor', 'Payroll/work acceptance authority; legal status authority bên ngoài',
  ['Pay period', 'Timesheet cutoff', 'Statutory due date nếu áp dụng', 'Notice period', 'Confidentiality survival'],
  [('Khoản lương/phí kỳ đã duyệt', 'B','S','B','S','payment', 'Timesheet/payroll/payee và payable exact đã được duyệt'),
   ('Reimbursement đã duyệt', 'B','S','B','S','payment', 'Chi phí có chứng từ và approval độc lập'),
   ('Milestone contractor', 'S','B','B','S','deliverable', 'Deliverable có phạm vi hữu hạn; không suy worker classification từ tên')],
  'Employment status, NDA và bảo mật liên tục là external/policy, không Atom có finality hữu hạn.',
  'USDT normal acceptance'),
]

# Fact-scoped requirements are logical roles, not appointed people or verified sources.
# Separate refs preserve the ability to enforce duties later without assuming that
# distinct role refs imply independent controllers or a mandate granted by this Skill.
FACT_ROLES = {
 1: {'SPECIFICATION':'Thẩm quyền xác nhận specification và đơn vị',
     'PROCUREMENT_APPROVAL':'Thẩm quyền duyệt mua hàng',
     'QUALITY_ACCEPTANCE':'Thẩm quyền nghiệm thu chất lượng/số lượng',
     'RETURN_REFUND':'Thẩm quyền quyết định trả hàng và payable refund'},
 2: {'METER_VALIDATION':'Thẩm quyền xác nhận meter và aggregation',
     'BILLING_AMOUNT':'Thẩm quyền chốt billing amount và pricing inputs',
     'OVERAGE_APPROVAL':'Thẩm quyền phê duyệt overage',
     'SLA_REMEDY':'Thẩm quyền quyết định SLA remedy'},
 3: {'DELIVERABLE_REVIEW':'Thẩm quyền đánh giá deliverable',
     'DEPENDENCY_VERIFICATION':'Thẩm quyền xác nhận client inputs/dependency',
     'CHANGE_ORDER_APPROVAL':'Thẩm quyền phê duyệt change order'},
 4: {'CAPACITY_RESERVATION':'Thẩm quyền xác nhận capacity reservation',
     'METER_VALIDATION':'Thẩm quyền xác nhận compute usage meter',
     'BILLING_AMOUNT':'Thẩm quyền chốt bill compute',
     'SLA_REMEDY':'Thẩm quyền xác định credit do capacity/SLA'},
 5: {'WORK_CERTIFICATION':'Thẩm quyền chứng nhận khối lượng công việc',
     'RETENTION_RELEASE':'Thẩm quyền quyết định release retention',
     'DEFECT_ASSESSMENT':'Thẩm quyền đánh giá defects',
     'VARIATION_APPROVAL':'Thẩm quyền phê duyệt variation'},
 6: {'POLICY_COVERAGE':'Thẩm quyền xác lập policy và coverage',
     'LOSS_ASSESSMENT':'Thẩm quyền đánh giá loss evidence',
     'CLAIM_DETERMINATION':'Thẩm quyền quyết định coverage cho claim',
     'PAYOUT_PAYEE':'Thẩm quyền chốt payee và payout amount',
     'RECOVERY_DETERMINATION':'Thẩm quyền xác lập recovery độc lập'},
 7: {'REGISTRY_TITLE':'Thẩm quyền registry/title theo phạm vi nguồn',
     'CUSTODY':'Thẩm quyền xác nhận custody',
     'ELIGIBILITY':'Thẩm quyền quyết định transfer/investor eligibility',
     'RECORD_DATE_ENTITLEMENT':'Thẩm quyền xác định entitlement tại record date',
     'COUPON_AMOUNT':'Thẩm quyền chốt coupon payable',
     'REDEMPTION_APPROVAL':'Thẩm quyền phê duyệt redemption'},
 8: {'SERVICE_ENTITLEMENT':'Thẩm quyền xác lập entitlement của kỳ dịch vụ',
     'BILLING_AMOUNT':'Thẩm quyền chốt periodic billing amount',
     'RENEWAL_CANCELLATION':'Thẩm quyền xác nhận renewal/cancellation gate',
     'PRORATION_CREDIT':'Thẩm quyền quyết định proration/credit'},
 9: {'DOCUMENT_PRECEDENCE':'Thẩm quyền giải quyết precedence MSA/SOW',
     'DELIVERABLE_REVIEW':'Thẩm quyền nghiệm thu deliverable SOW',
     'DEPENDENCY_VERIFICATION':'Thẩm quyền xác nhận dependency/client inputs',
     'CHANGE_ORDER_APPROVAL':'Thẩm quyền phê duyệt SOW change order'},
10: {'SUPPLIER_QUALIFICATION':'Thẩm quyền xác nhận supplier qualification',
     'PROCUREMENT_APPROVAL':'Thẩm quyền phê duyệt award/call-off',
     'QUALITY_ACCEPTANCE':'Thẩm quyền receiving và quality acceptance',
     'FRAMEWORK_BUDGET':'Thẩm quyền xác nhận budget/cap khung',
     'RECOVERY_DETERMINATION':'Thẩm quyền quyết định recovery call-off'},
11: {'USE_ENTITLEMENT':'Thẩm quyền xác lập quyền sử dụng tài sản',
     'HANDOVER_RETURN':'Thẩm quyền xác nhận bàn giao/trả tài sản',
     'DEPOSIT_RECONCILIATION':'Thẩm quyền chốt deposit balance cần trả',
     'DAMAGE_ASSESSMENT':'Thẩm quyền đánh giá damages/liability'},
12: {'WORK_ACCEPTANCE':'Thẩm quyền nghiệm thu công việc/timesheet',
     'PAYROLL_AMOUNT':'Thẩm quyền chốt remuneration payable',
     'EXPENSE_APPROVAL':'Thẩm quyền duyệt reimbursement',
     'WORKER_CLASSIFICATION':'Thẩm quyền external legal worker classification',
     'CONFIDENTIALITY_DETERMINATION':'Thẩm quyền external confidentiality/remedy determination'},
}

# Requirements selected per candidate, not a generic certifier that approves all facts.
FACT_REQUIREMENTS = {
 1: [('SPECIFICATION','PROCUREMENT_APPROVAL','QUALITY_ACCEPTANCE'),
     ('SPECIFICATION','PROCUREMENT_APPROVAL','QUALITY_ACCEPTANCE'),('RETURN_REFUND',)],
 2: [('METER_VALIDATION','BILLING_AMOUNT'),('METER_VALIDATION','BILLING_AMOUNT','OVERAGE_APPROVAL'),('SLA_REMEDY',)],
 3: [('DELIVERABLE_REVIEW',),('DELIVERABLE_REVIEW','DEPENDENCY_VERIFICATION'),('CHANGE_ORDER_APPROVAL',)],
 4: [('CAPACITY_RESERVATION',),('METER_VALIDATION','BILLING_AMOUNT'),('SLA_REMEDY',)],
 5: [('WORK_CERTIFICATION',),('DEFECT_ASSESSMENT','RETENTION_RELEASE'),('VARIATION_APPROVAL',)],
 6: [('POLICY_COVERAGE',),('LOSS_ASSESSMENT','CLAIM_DETERMINATION','PAYOUT_PAYEE'),('RECOVERY_DETERMINATION',)],
 7: [('REGISTRY_TITLE','CUSTODY','ELIGIBILITY'),('RECORD_DATE_ENTITLEMENT','COUPON_AMOUNT'),('REGISTRY_TITLE','CUSTODY','REDEMPTION_APPROVAL')],
 8: [('SERVICE_ENTITLEMENT','BILLING_AMOUNT'),('RENEWAL_CANCELLATION','SERVICE_ENTITLEMENT','BILLING_AMOUNT'),('PRORATION_CREDIT',)],
 9: [('DOCUMENT_PRECEDENCE','DELIVERABLE_REVIEW'),('DOCUMENT_PRECEDENCE','DELIVERABLE_REVIEW','DEPENDENCY_VERIFICATION'),('CHANGE_ORDER_APPROVAL',)],
10: [('SUPPLIER_QUALIFICATION','PROCUREMENT_APPROVAL','FRAMEWORK_BUDGET','QUALITY_ACCEPTANCE'),
     ('SUPPLIER_QUALIFICATION','PROCUREMENT_APPROVAL','FRAMEWORK_BUDGET','QUALITY_ACCEPTANCE'),('RECOVERY_DETERMINATION',)],
11: [('USE_ENTITLEMENT','HANDOVER_RETURN'),('HANDOVER_RETURN','DEPOSIT_RECONCILIATION'),('DAMAGE_ASSESSMENT',)],
12: [('WORK_ACCEPTANCE','PAYROLL_AMOUNT'),('EXPENSE_APPROVAL',),('WORK_ACCEPTANCE',)],
}


def principal(prefix, role, name, roles, ref, root=None, kind='UNKNOWN'):
    value = {'id':f'{prefix}-{role}', 'type':kind, 'name':name, 'roles':roles,
             'authorityStatus':'UNKNOWN', 'sourceRefs':[str(ref)]}
    if root:
        value['rootRef'] = f'{prefix}-{root}'
    return value


def money_terms(prefix, payer, receiver, config_id):
    """No quote or payable is fabricated: even the amount basis needs approval."""
    return {
        'status':'BLOCKED_UNQUOTED',
        'approvedNetPayable':{'value':None,'tokenAddress':None,'baseUnits':None,
                             'recipientRef':f'{prefix}-{receiver}','approvalRef':None},
        'escrowGrossValue':{'value':None,'tokenAddress':None,'baseUnits':None},
        'businessAmountBasis':'UNKNOWN_NET_OR_GROSS',
        'feeAllocation':{'feeBearerRef':None,'allocationBasis':'UNKNOWN','approvalRefs':[],
                         'grossUpAuthorized':False,'roundingPolicy':None},
        'actualFeeQuotation':{'status':'MISSING','configId':config_id,
                              'feePolicyAddress':None,'expectedFeePolicyHash':None,
                              'tokenAddress':None,'tokenDecimals':None,'quotedAtBlock':None,
                              'quoteValidityBasis':None,'allowedFinalizationRoutes':[],
                              'routePayouts':[],'quotationSourceRef':None},
        'requiredGates':['NET_GROSS_AMOUNT_BASIS_APPROVED',
                         'FEE_BEARER_AND_ANY_GROSS_UP_AUTHORIZED',
                         'ACTUAL_CONFIG_TOKEN_ROUTE_BOUND_FEE_QUOTATION_VERIFIED',
                         'ROUNDING_AND_EXPECTED_NET_RECEIPT_RECONCILED'],
        'mandatoryChecks':['Quote the actual fee snapshot for the exact config/token and authorized route; do not use an assumed universal rate.',
                           'Verify rootSeller net proceeds against approvedNetPayable in token base units after rounding.',
                           'A different dispute route requires separate fee/payout reconciliation; a normal-route quote is not a dispute payout guarantee.',
                           'Do not increase grossValue or treat protocol finality as debt discharge without independent authorization and reconciliation.'],
        'outcomeSemantics':{
            'RELEASE':{'cashRecipientRef':f'{prefix}-{receiver}',
                       'businessMeaning':'PAYMENT_ATTEMPT_REQUIRES_NET_RECEIPT_RECONCILIATION'},
            'REFUND':{'cashRecipientRef':f'{prefix}-{payer}',
                      'businessMeaning':'RETURN_OF_THIS_ESCROW_TO_PAYER_NOT_BUSINESS_CREDITOR_REFUND'},
            'CANCELLED':{'cashRecipientRef':f'{prefix}-{payer}',
                         'businessMeaning':'PENDING_ESCROW_CANCELLED_NOT_PAYMENT_OF_APPROVED_PAYABLE'},
            'EXPIRED':{'cashRecipientRef':f'{prefix}-{payer}',
                       'businessMeaning':'PENDING_ESCROW_EXPIRED_NOT_PAYMENT_OF_APPROVED_PAYABLE'},
            'SPLIT':{'cashRecipientRefs':[f'{prefix}-{payer}',f'{prefix}-{receiver}'],
                     'businessMeaning':'PARTIAL_CASH_SETTLEMENT_REQUIRES_AUTHORIZED_AMOUNT_AND_FEE_RECONCILIATION'},
        },
        'legalDebtDischarge':'NOT_ESTABLISHED_BY_PROTOCOL_OUTCOME_ALONE',
        'unpaidBalancePolicy':'UNKNOWN_REQUIRES_AUTHORIZED_BUSINESS_DETERMINATION',
    }


def require_runtime_emission_authorization(model, candidate):
    """Fail-closed precondition check only; this is not an ATP compiler/emitter.

    Passing this coarse gate would still require independent ABI, signature,
    quote freshness, balance and protocol validation. It emits no calldata.
    """
    blocked=[]
    if model.get('status')!='MATERIALIZABLE' or candidate.get('materializationStatus')!='MATERIALIZABLE':
        blocked.append('MODEL_AND_CANDIDATE_NOT_MATERIALIZABLE')
    if candidate.get('blockers') or model.get('materializationBlockers'):
        blocked.append('UNRESOLVED_MATERIALIZATION_BLOCKERS')
    authority=candidate.get('authority',{})
    if authority.get('status')!='VERIFIED' or not authority.get('grantedCapabilities'):
        blocked.append('ACTION_AUTHORIZATION_NOT_VERIFIED')
    mapping=candidate.get('runtimeMapping',{})
    if any(mapping.get(k) is None for k in ('rootBuyerAddress','rootSellerAddress','payerAddress')):
        blocked.append('ROOT_AND_PAYER_ADDRESS_BINDINGS_UNKNOWN')
    policy=mapping.get('timePolicy',{})
    if any(policy.get(k) is None for k in ('acceptanceWindow','reacceptanceWindow','executionDuration','challengeWindow')):
        blocked.append('TIME_POLICY_UNKNOWN')
    terms=candidate.get('monetaryTerms',{})
    if any(terms.get(k,{}).get('value') is None for k in ('approvedNetPayable','escrowGrossValue')):
        blocked.append('NET_OR_GROSS_AMOUNT_UNKNOWN')
    quote=terms.get('actualFeeQuotation',{})
    if quote.get('status')!='VERIFIED' or not quote.get('quotationSourceRef') or not quote.get('routePayouts'):
        blocked.append('ACTUAL_FEE_QUOTATION_NOT_VERIFIED')
    required=set(authority.get('commercialCommitmentApprovers',[])+authority.get('rootWalletSignerRefs',[])
                 +authority.get('evidenceEvaluatorRefs',[]))
    acceptance=authority.get('businessAcceptanceAuthorityRef')
    if acceptance:required.add(acceptance)
    bindings={b['principalRef']:b for b in model.get('authorityBindings',[])}
    if any(bindings.get(r,{}).get('assignmentStatus')!='VERIFIED' or not bindings.get(r,{}).get('mandateRef') for r in required):
        blocked.append('REQUIRED_ACTION_AND_FACT_MANDATES_UNKNOWN')
    if blocked:
        raise ValueError('Runtime emission rejected: '+','.join(blocked))
    return {'scope':'PRECONDITION_GATE_ONLY_NOT_FULL_COMPILATION','calldataEmitted':False}


manifest = json.loads((DEPLOY/'deployment-manifest.json').read_text(encoding='utf-8'))
live = json.loads((DEPLOY/'live-results.json').read_text(encoding='utf-8'))
catalog = []
for number, domain in enumerate(DOMAINS, 1):
    slug, title, buyer_name, seller_name, verifier, clocks, units, hazard, prior_label = domain
    prefix = f'D{number:02}'
    ref = DOC/'Skill/caem-atomizer/references'/f'{slug}.md'
    principals = [principal(prefix,'B',buyer_name,['COMMERCIAL_PARTY_B'],ref),
                  principal(prefix,'S',seller_name,['COMMERCIAL_PARTY_S'],ref)]
    for party in ('B','S'):
        principals.extend([
            principal(prefix,f'{party}-COMMITMENT_APPROVER',f'Vai trò phê duyệt commitment của {party}',
                      ['COMMERCIAL_COMMITMENT_APPROVER'],ref,root=party),
            principal(prefix,f'{party}-ROOT_WALLET_SIGNER',f'Vai trò ví/chữ ký root của {party}',
                      ['ROOT_WALLET_SIGNER_REQUIREMENT'],ref,root=party),
        ])
    for role, name, roles in [
        ('OBSERVER','Nguồn observation chưa xác định',['EVIDENCE_ONLY']),
        ('AGENT','AI planner chưa có mandate execution',['PLANNER_BY_DEFAULT']),
        ('DELEGATED_EXECUTOR','Vai trò delegate/executor cần mandate riêng',['DELEGATED_EXECUTOR_REQUIREMENT']),
        ('EXECUTOR_OPERATOR','Vai trò operator của executor nếu có',['EXECUTOR_OPERATOR_REQUIREMENT']),
        ('SUBMITTER','Vai trò gửi transaction, không tự có quyền quyết định',['TRANSACTION_SUBMITTER_REQUIREMENT']),
    ]:
        principals.append(principal(prefix,role,name,roles,ref))
    external_authorities=[]
    for fact, label in FACT_ROLES[number].items():
        principals.append(principal(prefix,f'FACT-{fact}',label,[f'FACT_AUTHORITY_{fact}'],ref))
        external_authorities.append({'id':f'{prefix}-EA-{fact}','type':'FACT_SCOPED_AUTHORITY_REQUIREMENT',
                                     'principalRef':f'{prefix}-FACT-{fact}','scope':[fact],
                                     'authorityBasis':'UNKNOWN','mandateRef':None,'address':None,
                                     'controllerRef':None,'directMutationPrivilege':False,
                                     'grantedCapabilities':[],'sourceRefs':[str(ref)]})
    objects, atoms, evidence, relations = [], [], [], []
    for index, (label, obligor, obligee, payer, receiver, unit, gate) in enumerate(units, 1):
        aid, oid, eid = f'{prefix}-A{index}', f'{prefix}-O{index}', f'{prefix}-E{index}'
        acceptance_ref=f'{prefix}-BUSINESS_ACCEPTANCE_A{index}'
        principals.append(principal(prefix,f'BUSINESS_ACCEPTANCE_A{index}',
                                    f'Vai trò business acceptance cho {label}',
                                    ['BUSINESS_ACCEPTANCE_AUTHORITY_REQUIREMENT'],ref))
        facts=FACT_REQUIREMENTS[number][index-1]
        evidence_ids=[eid]+[f'{eid}-{fact}' for fact in facts]
        objects.append({'id': oid, 'class': 'PAYABLE' if unit=='payment' else 'BOUNDED_COMMERCIAL_UNIT',
                        'description': label, 'unit': unit, 'sourceRefs': [str(ref)]})
        atom = {
            'id': aid, 'obligorRef': f'{prefix}-{obligor}', 'obligeeRef': f'{prefix}-{obligee}',
            'beneficiaryRef': f'{prefix}-{obligee}', 'payerRef': f'{prefix}-{payer}',
            'settlementReceiverRef': f'{prefix}-{receiver}', 'objectRef': oid,
            'obligationType': 'EXACT_PAYABLE_AFTER_AUTHORIZATION' if unit=='payment' else 'BOUNDED_PERFORMANCE',
            'quantity': {'mode': 'NONE' if unit=='payment' else 'UNKNOWN', 'unit': unit, 'value': None},
            'consideration': {'mode': 'UNKNOWN', 'value': None, 'currency': None},
            'time': {x: None for x in ['notBefore','target','deadline','period','challengeUntil','expiry']},
            'authority': {'status':'UNKNOWN', 'requiredPrincipalRef':f'{prefix}-{payer}',
                          'capability':'ACTION_SPECIFIC_MANDATE_REQUIRED',
                          'commercialParties':[f'{prefix}-B',f'{prefix}-S'],
                          'commercialCommitmentApprovers':[f'{prefix}-B-COMMITMENT_APPROVER',f'{prefix}-S-COMMITMENT_APPROVER'],
                          'rootWalletSignerRefs':[f'{prefix}-{payer}-ROOT_WALLET_SIGNER',f'{prefix}-{receiver}-ROOT_WALLET_SIGNER'],
                          'businessAcceptanceAuthorityRef':acceptance_ref,
                          'factAuthorityRequirementRefs':[f'{prefix}-EA-{fact}' for fact in facts],
                          'evidenceEvaluatorRefs':[f'{prefix}-FACT-{fact}' for fact in facts],
                          'observerRef':f'{prefix}-OBSERVER',
                          'delegatedExecutorRef':f'{prefix}-DELEGATED_EXECUTOR',
                          'executorOperatorRef':f'{prefix}-EXECUTOR_OPERATOR',
                          'transactionSubmitterRef':f'{prefix}-SUBMITTER',
                          'rootAuthorizationBindings':'UNKNOWN_REQUIRES_PARTY_TO_WALLET_MANDATE',
                          'evidenceSubmissionImpliesCompletionAuthority':False,
                          'businessAcceptanceImpliesRootSigningAuthority':False,
                          'commitmentApprovalImpliesTransactionSigningAuthority':False,
                          'grantedCapabilities':[]},
            'evidenceRequirementRefs': evidence_ids, 'sourceRefs': [str(ref)],
            'monetaryTerms':money_terms(prefix,payer,receiver,manifest['configId']),
            'materializationStatus':'BLOCKED',
            'blockers':['NO_SOURCE_COMMERCIAL_AGREEMENT','ROOT_IDENTITIES_AND_MANDATES_UNKNOWN',
                        'EXACT_VALUE_AND_TOKEN_UNKNOWN','NET_GROSS_FEE_ALLOCATION_UNAPPROVED',
                        'ACTUAL_FEE_QUOTATION_MISSING','FACT_SCOPED_AUTHORITIES_AND_MANDATES_UNKNOWN',
                        'ROOT_WALLET_SIGNER_BINDINGS_UNKNOWN','TIME_TERMS_AND_DEFAULT_RELEASE_NOT_APPROVED', gate],
            'runtimeMapping': {
                'status':'PROPOSED_AFTER_GATES', 'rootBuyerRef':f'{prefix}-{payer}',
                'rootSellerRef':f'{prefix}-{receiver}', 'payerRef':f'{prefix}-{payer}',
                'refundBeneficiaryRef':f'{prefix}-{payer}',
                'rootBuyerWalletSignerRef':f'{prefix}-{payer}-ROOT_WALLET_SIGNER',
                'rootSellerWalletSignerRef':f'{prefix}-{receiver}-ROOT_WALLET_SIGNER',
                'rootBuyerAddress':None,'rootSellerAddress':None,'payerAddress':None,
                'immediateCallerBinding':'UNKNOWN_MUST_EQUAL_PAYER_AT_CREATE',
                'sponsoredPayerOrExecutor':'NOT_AUTHORIZED_BY_THIS_TEMPLATE',
                'atpQuantity':0, 'assetPolicy':{'assetId':'0x'+'00'*32,'releaseDisposition':'NONE'},
                'quantityExplanation':'Payment-only projection; commercial quantity remains in object/policy. Registered ATP asset branch needs separate issuer and balance authorization.',
                'acceptanceModeProposal':'SELLER', 'completionModeProposal':'ROOT_ONLY',
                'resolutionPolicyProposal':{'openingMode':'EITHER_ROOT','negotiationWindow':None,
                                           'authorityProfileHash':'READ_FROM_CONFIG', 'arbitrationAgreementHash':None},
                'timePolicy':dict.fromkeys(['acceptanceWindow','reacceptanceWindow','executionDuration','challengeWindow']),
                'timePolicyBinding':'runtime-authority-timepolicy.md',
                'materializationGate':gate, 'defaultActiveTimeoutOutcome':'RELEASE_TO_ROOT_SELLER',
                'mandatoryGate':'Approve timeout release, early completion, pending cancellation/expiry and debt-outcome semantics; authorize fee allocation and verify an actual route-specific fee quotation before materialization.',
                'grossValueSource':'monetaryTerms.escrowGrossValue; never copy an approved net payable without fee reconciliation',
                'settlementOutcomeBinding':'monetaryTerms.outcomeSemantics; protocol REFUND returns escrow to this payer, not necessarily the business refund recipient',
                'commercialPolicyHashRole':'Integrity commitment only; AtomCore does not execute arbitrary policy clauses.',
                'businessAuthorityGranted':False,
            },
        }
        atoms.append(atom)
        evidence.append({'id':eid,'forAtomRef':aid,'type':'AUTHORIZED_COMMERCIAL_AGREEMENT',
                         'requiredApproverRefs':[f'{prefix}-B-COMMITMENT_APPROVER',f'{prefix}-S-COMMITMENT_APPROVER'],
                         'requiredFor':'MATERIALIZATION','authorityStatus':'UNKNOWN','status':'MISSING',
                         'description':gate})
        for fact in facts:
            evidence.append({'id':f'{eid}-{fact}','forAtomRef':aid,'type':fact,
                             'externalAuthorityRef':f'{prefix}-EA-{fact}',
                             'evaluatorPrincipalRef':f'{prefix}-FACT-{fact}',
                             'observerPrincipalRef':f'{prefix}-OBSERVER',
                             'requiredFor':'MATERIALIZATION','authorityStatus':'UNKNOWN',
                             'status':'MISSING','verificationState':'NOT_VERIFIED',
                             'description':f'Candidate fact requirement: {FACT_ROLES[number][fact]}; scope and mandate must be confirmed from the actual agreement.'})
    # Optional temporal links are explicitly proposed, never facts or core-enforced constraints.
    if number in [3,8,9,10]:
        relations.append({'id':f'{prefix}-R1','type':'MATERIALIZES_AFTER',
                          'fromRef':f'{prefix}-A2','toRef':f'{prefix}-SI','sourceRefs':[str(ref)]})
    if number in [1,2,4,8,10]:
        relations.append({'id':f'{prefix}-R2','type':'RECOVERY_OF',
                          'fromRef':f'{prefix}-A3','toRef':f'{prefix}-A1','sourceRefs':[str(ref)]})
    prior = next(x for x in live['scenarioAtoms'] if x['label']==prior_label)
    model = {
        'caemIrVersion':'0.2','intentId':f'CAEM-TEMPLATE-{prefix}',
        'source':{'kind':'DOMAIN_REFERENCE_DERIVED_TEMPLATE','commercialAgreementProvided':False,
                  'reference':str(ref),'referenceSHA256':hashlib.sha256(ref.read_bytes()).hexdigest()},
        'domain':{'id':slug,'label':title}, 'authorityEffect':'NONE',
        'principals':principals, 'objects':objects, 'clauses':[],
        'authorityBindings':[{'principalRef':p['id'],'address':None,'controllerRef':None,
                              'assignmentStatus':'UNKNOWN','mandateRef':None,'grantedCapabilities':[]}
                             for p in principals],
        'authoritySeparation':{'logicalRoleReferencesDistinct':True,
                              'actualPersonOrControllerIndependence':'UNKNOWN',
                              'roleCoincidencePolicy':'REQUIRES_SOURCE_POLICY_AND_MANDATE; distinct role IDs neither prove independence nor authorize substitution',
                              'skillGrantsAuthority':False},
        'standingIntents':[{'id':f'{prefix}-SI','principalRef':f'{prefix}-B','objectClass':slug,
                           'constraints':{'scope':'CANDIDATE_TEMPLATE_ONLY','commercialApproval':'UNKNOWN',
                                          'doesNotAuthorizeOtherPartySpending':True,
                                          'futurePeriodOrContingentAmount':'MATERIALIZE_ONLY_AFTER_EXACT_TERMS_AND_MANDATE'},
                           'validFrom':None,'validUntil':None,'revocable':True,'sourceRefs':[str(ref)]}],
        'candidateAtoms':atoms,'relations':relations,'settlementGroups':[],
        'evidenceRequirements':evidence,
        'externalAuthorities':external_authorities,
        'unassignedAuthorityScopes':[{'authorityRef':a['id'],'scope':a['scope'],
                                      'requiredForCandidate':'UNKNOWN_REQUIRES_SOURCE_FACTS'}
                                     for a in external_authorities
                                     if not any(a['id'] in atom['authority']['factAuthorityRequirementRefs'] for atom in atoms)],
        'ambiguities':['Không có hợp đồng, giá, lịch hay mandate của một giao dịch domain thực tế.',
                       'Beneficiary bên thứ ba nếu có cần thêm principal; không mặc định đồng nhất với party B.'],
        'assumptions':['Đây là decomposition đề xuất để thiết kế, không phải cam kết được người dùng ký.',
                       'Ba unit là các ví dụ có thể độc lập, không mặc định đều phát sinh hoặc đều phải thanh toán.',
                       'Hai ký hiệu B/S là principal nghiệp vụ; ATP rootBuyer/rootSeller ánh xạ theo cash direction từng Atom.',
                       'Legal-person kind, wallet address, controller, mandate và fact-scope assignment đều UNKNOWN; logical role IDs không chứng minh người/controller độc lập.',
                       'Protocol REFUND/CANCELLED/EXPIRED của khoản payout trả về payer và không tự thanh toán nghĩa vụ đối với creditor.',
                       'Không tạo Atom thanh toán thứ hai cho consideration đã nằm trong cùng Atom performance.',
                       'Quan hệ graph do ứng dụng kiểm soát; không tự tạo cross-Atom atomicity.'],
        'relationAssumptions':[{'relationRef':r['id'],'status':'PROPOSED_NOT_SOURCE_CONFIRMED',
                                'assumption':f'Proposed {r["type"]} endpoint {r["fromRef"]} -> {r["toRef"]}; exact target, condition and authorizing principal remain unconfirmed.',
                                'enforcedBeforeConfirmation':False} for r in relations],
        'materializationBlockers':['COMMERCIAL_FACTS_AND_APPROVALS_MISSING',
                                  'FACT_SCOPED_AUTHORITY_AND_ROOT_SIGNER_MANDATES_UNRESOLVED',
                                  'NET_GROSS_FEE_ALLOCATION_AND_ACTUAL_QUOTATION_UNRESOLVED',
                                  'CURRENT_TESTNET_AUTHORITY_CONTROLLERS_NOT_INDEPENDENT', hazard],
        'status':'CANDIDATE',
        'businessClocks':[{'name':x,'value':None,'enforcement':'EXTERNAL_APPLICATION_OR_AUTHORITY','mappedAutomatically':False} for x in clocks],
        'runtimeBinding':{'chainId':97,'protocolVersion':'2.4.0','atomCore':manifest['modules']['AtomCore'],
                          'configId':manifest['configId'], 'manifest':str(DEPLOY/'deployment-manifest.json'),
                          'domainIdIsNotOnchainWhitelist':True},
        'priorRuntimeEvidence':{'scope':'GENERIC_PRIMITIVE_ONLY_NOT_A_LIVE_DOMAIN_SCENARIO', **prior},
    }
    save(HERE/'models'/f'{slug}.json',model)
    catalog.append({'domain':slug,'label':title,'model':f'models/{slug}.json',
                    'candidateAtoms':len(atoms),'businessClocks':clocks,'criticalBoundary':hazard,
                    'factAuthorityRequirements':list(FACT_ROLES[number]),
                    'legalPersonKind':'UNKNOWN','authorityEffect':'NONE',
                    'monetaryTermsStatus':'BLOCKED_UNQUOTED',
                    'fixtureExecutionDuration':0 if number in [2,5,6,7,12] else 600})

save(HERE/'domain-catalog.json',{'status':'CANDIDATE','authorityEffect':'NONE','domains':catalog})
inventory=[]
for base in [DOC/'Skill', DOC/'caem-commercial-shared']:
    for path in sorted(base.rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts:
            inventory.append({'path':str(path),'bytes':path.stat().st_size,
                              'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
# The original inventory accompanies the before-update backup and is immutable here.
# Subsequent rebuilds capture the current files separately, including during edits.
inventory_name='source-current-inventory.json' if any(HERE.glob('*.zip')) or (HERE/'source-inventory.json').exists() else 'source-inventory.json'
save(HERE/inventory_name,{'roots':[str(DOC/'Skill'),str(DOC/'caem-commercial-shared')],
                         'scope':'LOCAL_SNAPSHOT_NOT_CANONICAL_DRIVE_IDENTITY_RESOLUTION',
                         'captureConsistency':'FILEWISE_SNAPSHOT; rerun after concurrent source edits for final hashes',
                         'files':inventory})
print(f'Built {len(catalog)} domain models, {sum(x["candidateAtoms"] for x in catalog)} blocked candidates; pinned {len(inventory)} source files.')
