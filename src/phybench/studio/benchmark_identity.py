"""Management-only identities for formal batches; never model observations."""
from phybench.core.provenance import capture_provenance, fingerprint
from phybench.tasks import get_task
from .agent import build_request_contract
from .catalog import get_task_config

SCHEMA = 'phybench.benchmark-identity.v2'


def catalog_task(task):
    metadata = get_task(task.task_id).metadata
    return {**task.public(), 'task_type': metadata.get('task_type'),
            'version': metadata.get('version'),
            'evaluation_protocol': metadata.get('evaluation_protocol')}


def model_settings(client):
    config = client.config
    names = ('model', 'reasoning_effort', 'reasoning_summary', 'max_output_tokens',
             'timeout_seconds', 'max_request_bytes', 'max_model_images',
             'thinking_budget_tokens', 'anthropic_version', 'beta', 'system_prefix',
             'user_agent', 'insecure_skip_verify', 'tls_cert_sha256',
             'temperature', 'top_p', 'api_seed', 'model_revision', 'supports_json_schema',
             'visual_reader_max_output_tokens', 'visual_reader_reasoning_effort')
    settings = {name: getattr(config, name) for name in names if hasattr(config, name)}
    for name in ('temperature', 'top_p'):
        if settings.get(name) is None:
            settings.pop(name, None)
    settings['provider'] = type(client).__module__ + '.' + type(client).__qualname__
    settings['endpoint_sha256'] = fingerprint(getattr(config, 'base_url', None))
    # Authentication rotation is not an experimental setting. Other custom
    # headers may select a backend or API behavior; bind their content by hash.
    headers = [(k, v) for k, v in getattr(config, 'extra_headers', ())
               if not any(token in k.lower() for token in ('authorization','key','token','secret','cookie'))]
    settings['extra_headers_sha256'] = fingerprint(headers)
    return settings


def build_identity(task_ids, difficulty, client):
    if not isinstance(task_ids, list) or not task_ids or any(not isinstance(t,str) for t in task_ids):
        raise ValueError('tasks must be a nonempty array of registered IDs')
    tasks = {}
    for task_id in dict.fromkeys(task_ids):
        task = get_task_config(task_id)
        task.normalize_difficulty(difficulty)
        metadata = get_task(task_id).metadata
        contract = build_request_contract(task, client)
        tasks[task_id] = {'version': metadata.get('version'),
            'evaluation_protocol': metadata.get('evaluation_protocol'),
            'condition_protocol': metadata.get('condition_protocol'),
            'difficulties': [row['id'] for row in task.difficulties],
            'request_contract_sha256': fingerprint(contract)}
    runtime = capture_provenance()
    if not runtime['source_sha256'] or not runtime['assets_sha256']:
        raise RuntimeError('Formal identity requires available source and asset fingerprints')
    settings = model_settings(client)
    identity = {'schema': SCHEMA, 'runtime': runtime, 'model_settings': settings,
                'resolved_model': client.config.model, 'tasks': tasks}
    return {**identity, 'sha256': fingerprint(identity)}


def for_task(identity, task_id):
    """Same projection in preflight, guarded creation, and saved results."""
    return {'schema': identity['schema'], 'runtime': identity['runtime'],
            'model_settings': identity['model_settings'],
            'resolved_model': identity['resolved_model'], 'task': task_id,
            'task_identity': identity['tasks'][task_id]}
