#!/usr/bin/env python3
import os
from flask import Flask, abort, request, jsonify, g, url_for
from flask.ext.sqlalchemy import SQLAlchemy
from flask.ext.httpauth import HTTPBasicAuth
from passlib.apps import custom_app_context as pwd_context
from itsdangerous import (TimedJSONWebSignatureSerializer
                          as Serializer, BadSignature, SignatureExpired)
from flask.ext.restful import reqparse, abort, Api, Resource

import signal
#signal.signal(signal.SIGCHLD,signal.SIG_IGN)
#signal.signal(signal.SIGCHLD,signal.SIG_DFL)
#signal.signal(signal.SIGPIPE,signal.SIG_IGN)

app = Flask(__name__)
app.config['SECRET_KEY'] = 'the quick brown fox jumps over the lazy dog'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///db/db.sqlite'
app.config['SQLALCHEMY_COMMIT_ON_TEARDOWN'] = True
api = Api(app)

# extensions
db = SQLAlchemy(app)
auth = HTTPBasicAuth()
admauth = HTTPBasicAuth()

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(32), index=True)
    password_hash = db.Column(db.String(64))

    def hash_password(self, password):
        self.password_hash = pwd_context.encrypt(password)

    def verify_password(self, password):
        return pwd_context.verify(password, self.password_hash)

    def generate_auth_token(self, expiration=600):
        s = Serializer(app.config['SECRET_KEY'], expires_in=expiration)
        return s.dumps({'id': self.id})

    @staticmethod
    def verify_auth_token(token):
        s = Serializer(app.config['SECRET_KEY'])
        try:
            data = s.loads(token)
        except SignatureExpired:
            return None    # valid token, but expired
        except BadSignature:
            return None    # invalid token
        user = User.query.get(data['id'])
        return user

@auth.verify_password
def verify_password(username_or_token, password):
    # first try to authenticate by token
    user = User.verify_auth_token(username_or_token)
    if not user:
        # try to authenticate with username/password
        user = User.query.filter_by(username=username_or_token).first()
        if not user or not user.verify_password(password):
            return False
    g.user = user
    return True

@admauth.verify_password
def verify_password(username_or_token, password):
    if username_or_token != 'admin':
        return False
    # first try to authenticate by token
    user = User.verify_auth_token(username_or_token)
    if not user:
        # try to authenticate with username/password
        user = User.query.filter_by(username=username_or_token).first()
        if not user or not user.verify_password(password):
            return False
    g.user = user
    return True

@app.route('/api/initadmin', methods=['POST'])
def admin_user():
    username = 'admin'
    password = request.json.get('password')
    if username is None or password is None:
        abort(400)    # missing arguments
    if User.query.filter_by(username=username).first() is not None:
        abort(400)    # existing user
    user = User(username=username)
    user.hash_password(password)
    db.session.add(user)
    db.session.commit()
    return (jsonify({'username': user.username}), 201,
            {'Location': url_for('get_user', id=user.id, _external=True)})

import json
@app.route('/api/users/list')
@admauth.login_required
def get_user_list():
    users = User.query.order_by(User.id)
    if not users:
        abort(400)

    allresult = []
    for user in users:
        result = {}
        result['id'] = user.id
        result['username'] = user.username
        allresult.append(result)
    return json.dumps(allresult, indent=4)

@app.route('/api/users', methods=['POST'])
@admauth.login_required
def new_user():
    username = request.json.get('username')
    password = request.json.get('password')
    if username is None or password is None:
        abort(400)    # missing arguments
    if User.query.filter_by(username=username).first() is not None:
        abort(400)    # existing user
    user = User(username=username)
    user.hash_password(password)
    db.session.add(user)
    db.session.commit()
    return (jsonify({'username': user.username}), 201,
            {'Location': url_for('get_user', id=user.id, _external=True)})

@app.route('/api/users/<int:id>')
@admauth.login_required
def get_user(id):
    user = User.query.get(id)
    if not user:
        abort(400)
    return jsonify({'username': user.username})

@app.route('/api/users/<int:id>', methods=['DELETE'])
@admauth.login_required
def delete_user(id):
    user = User.query.get(id)
    if not user:
        abort(400)
    #User.query.filter(user.id == id).delete()
    db.session.delete(user)
    db.session.commit()
    return jsonify({'result': True})

token_parser = reqparse.RequestParser()
token_parser.add_argument("token", type=str, help="token")

def verify_token():
    if not checkauth:
        return True
    args = token_parser.parse_args()
    if not args.token:
        return False
    user = User.verify_auth_token(args.token)
    if user:
        g.user = user
        return True
    else:
        return False

login_parser = reqparse.RequestParser()
login_parser.add_argument('username', type=str, help='username')
login_parser.add_argument("password", type=str, help="password")

@app.route('/api/admpassword', methods=['POST'])
@auth.login_required
def admchange_password():
    username = request.json.get('username')
    password = request.json.get('password')
    if username is None or password is None:
        abort(400)    # missing arguments
    if g.user.username != 'admin' and g.user.username != username:
        abort(400)    # missing arguments
    user = User.query.filter_by(username=username).first()
    user.hash_password(password)
    db.session.merge(user)
    db.session.commit()
    return (jsonify({'username': user.username}), 200,
            {'Location': url_for('get_user', id=user.id, _external=True)})

@app.route('/api/password', methods=['POST'])
#@auth.login_required
def change_password():
    if not verify_token():
        return 'Unauthorized Access', 400
    args = login_parser.parse_args()
    #username = request.json.get('username')
    #password = request.json.get('password')
    username = args.username
    password = args.password
    if username is None or password is None:
        abort(400)    # missing arguments
    if g.user.username != 'admin' and g.user.username != username:
        abort(400)    # missing arguments
    user = User.query.filter_by(username=username).first()
    user.hash_password(password)
    db.session.merge(user)
    db.session.commit()
    return (jsonify({'username': user.username}), 200,
            {'Location': url_for('get_user', id=user.id, _external=True)})

def only_verify_password(username, password):
    user = User.query.filter_by(username=username).first()
    if not user or not user.verify_password(password):
        return False
    g.user = user
    return True

@app.route('/api/token')
#@auth.login_required
def get_auth_token():
    args = login_parser.parse_args()
    if not args.username or not args.password:
        return 'Unauthorized Access', 400
    if not only_verify_password(args.username, args.password):
        return 'Unauthorized Access', 400
  
    token = g.user.generate_auth_token(1800)
    return jsonify({'token': token.decode('ascii'), 'duration': 1800})

import logging
from library import hcicom
from library.hcicom import logger, logger2
from library import hcilock
from library import hcimodule
import multiprocessing

hcicom.SetLog(True)
logger.setLevel(logging.INFO)
logger2.setLevel(logging.INFO)
hcicom.runincmdmode = False
hcilock.unlockmode(mode='all', number=None, level='safe')

returnmode = 1

def goodresult(result):
    realresult = {'Success': result}
    return realresult, 200

def errorresult(result):
    logger.error(result)
    realresult = {'Fail': result}
    return realresult, 400

init_parser = reqparse.RequestParser()
init_parser.add_argument('subcmd', type=str, help='subcmd parameter')
init_parser.add_argument("infile", type=str, help="config input file")
init_parser.add_argument("mode", type=str, help="config mode data")
init_parser.add_argument("authfile", type=str, help="auth file for hciceph cluster")
init_parser.add_argument("outfile", type=str, help="output file for collectauth or outhost and dumpdb")
init_parser.add_argument("dumpdb", type=str, help="output file for collectauth or outhost and dumpdb")
init_parser.add_argument('servers', type=str, help='hostname or hostlist or all')
init_parser.add_argument('password', type=str, help='password for setup ssh no password')
init_parser.add_argument('cluster', type=str, help='cluster name for init first operator')

class init(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400

        configfile = "/hciceph/data/config.yml"
        configosdfile = "/hciceph/data/configosd.yml"
        authfile = "/hciceph/data/hcicephauth.crt"

        args = init_parser.parse_args()
        args.hostfile = "/etc/ansible/hosts"
        args.dumpdb="/hciceph/data/config.dump"
        args.dumpmode="yaml"

        if subcmd == 'initdb':
            args.infile = configfile
            args.subcmd = subcmd
            args.mode = 'main'
            result = hcimodule.initprocess(args)

            args.infile = configosdfile
            if os.path.exists(args.infile) :
                args.mode = 'osd'
                result = hcimodule.initprocess(args)

            args.infile = configfile
            args.authfile = authfile
            if os.path.exists(args.authfile) :
                args.subcmd = 'writeauth'
                hcimodule.initprocess(args)
        else:
            args.infile = configfile
            args.hostfile = "/etc/ansible/hosts"
            args.dumpdb="/hciceph/data/config.dump"
            args.dumpmode="yaml"
            args.subcmd = subcmd
            result = hcimodule.initprocess(args)
        return result

class init2(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400

        args = init_parser.parse_args()
        args.hostfile = "/etc/ansible/hosts"
        args.dumpdb="/hciceph/data/config.dump"
        args.dumpmode="yaml"

        args.subcmd = subcmd
        if subcmd == 'initdb':
            args.mode = 'all'
            result = hcimodule.initprocess(args)
        else:
            args.hostfile = "/etc/ansible/hosts"
            args.dumpdb="/hciceph/data/config.dump"
            args.dumpmode="yaml"
            result = hcimodule.initprocess(args)
        return result


api.add_resource(init, '/init/<subcmd>')
api.add_resource(init2, '/init2/<subcmd>')

class upload(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        try:
            f = request.files['filename']

            if subcmd =='addimport' or subcmd =='delimport':
                args = op_parser.parse_args()
                args.subcmd = subcmd
                args.subcmd2 = 'any'
                uploadfile = '/tmp/addordel.yml'
                f.save(uploadfile)
                args.infile = uploadfile
                result = hcimodule.dbprocess(args)
                os.remove(uploadfile)    
                return result

            args = init_parser.parse_args()
            if subcmd == 'config':
                savefile = '/hciceph/data/config.yml'
                uploadfile = savefile + '.tmp'
                args.infile = uploadfile
                args.subcmd = 'checkyml'
            elif subcmd == 'osdconfig':
                savefile = '/hciceph/data/configosd.yml'
                uploadfile = savefile + '.tmp'
                args.infile = uploadfile
                args.subcmd = 'checkyml'
            elif subcmd == 'authcrt':
                savefile = '/hciceph/data/hcicephauth.crt'
                uploadfile = savefile + '.tmp'
                args.authfile = uploadfile
                args.subcmd = 'writeauth'
            elif subcmd == 'cephdefaults':
                savefile = '/hciceph/data/ceph.defaults'
                uploadfile = savefile + '.tmp'
                args.infile = uploadfile
                args.subcmd = 'cephdefaults'
            else:
                msg = "No subcmd({}) for upload".format(subcmd)
                result = {'msg':msg, 'operation':'upload', 'func':'upload'}
                raise Exception(result)
            f.save(uploadfile)
            args.hostfile = None
            args.dumpmode = None
            result = hcimodule.initprocess(args)
            if 'Fail' in result[0]:
                os.remove(uploadfile)    
            if 'Success' in result[0]:
                os.rename(uploadfile, savefile)
            return result
        except Exception as result:
            if result.args:
                realresult = result.args
            else:
                realresult = str(result)            
            return errorresult(realresult)
        except:
            msg = "Error subcmd({}) for upload".format(subcmd)
            result = {'msg':msg, 'operation':'upload', 'func':'upload'}
            return errorresult(result)

api.add_resource(upload, '/upload/<subcmd>')

tools_parser = reqparse.RequestParser()
tools_parser.add_argument('servers', type=str, help='hostname or hostlist or all')
tools_parser.add_argument('number', type=str, help='number for mvosd')
tools_parser.add_argument("infile", type=str, help="config input file")

class ToolsApi(Resource):
    def get(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400

        args = tools_parser.parse_args()
        if subcmd != 'initinfo' and subcmd != 'svclist' and subcmd != 'display-etcd' and \
           subcmd != 'backup-etcd' and subcmd != 'restore-etcd':
            msg = "Error subcmd for this operation"
            return errorresult(msg)
        args.subcmd = subcmd
        result = hcimodule.toolsprocess(args)
        return result

    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = tools_parser.parse_args()
        if subcmd == 'clearconfig':
            for filename in ['/hciceph/data/config.yml', '/hciceph/data/configosd.yml', '/hciceph/data/ceph.defaults']:
                if os.path.exists(filename) :
                    os.remove(filename)    
            msg = "clear the import file"
            result = {'msg':msg, 'operation':'clearconfig', 'func':'tools'}
            result = {'Success': result}
            return result, 200

        msg = "Error subcmd({}) for tools".format(subcmd)
        result = {'msg':msg, 'operation':'upload', 'func':'upload'}
        return errorresult(result)

api.add_resource(ToolsApi, '/tools/<subcmd>')

@app.route('/download/<filename>')
def download(filename):
    if not verify_token():
        return 'Unauthorized Access', 400
   
    if filename == 'backup':
        localname = 'hciceph_data.tar.gz'
        args = tools_parser.parse_args()
        args.subcmd = 'backup'
        result = hcimodule.toolsprocess(args)
        downfile = '/hciceph/data/hciceph_data.tar.gz'
    elif filename == 'db':
        downfile = hcicom.dbname
        localname = 'hciceph.db'
    elif filename == 'log':
        downfile = hcicom.logfile
        localname = 'logger.txt'
    elif filename == 'etcddump':
        args = tools_parser.parse_args()
        args.subcmd = 'backup-etcd'
        result = hcimodule.toolsprocess(args)
        downfile = '/hciceph/data/etcddata.dump'
        localname = 'etcddata.dump'
    elif filename == 'config':
        downfile = '/hciceph/data/config.yml'
        localname = 'config.yml'
    elif filename == 'osdconfig':
        downfile = '/hciceph/data/configosd.yml'
        localname = 'configosd.yml'
    elif filename == 'cephdefaults':
        downfile = '/hciceph/data/ceph.defaults'
        localname = 'ceph.defaults'
    elif filename == 'dumpdbyaml' or filename == 'dumpdblist':
        args = init_parser.parse_args()
        if filename == 'dumpdblist':
            args.dumpmode="list"
            localname = 'configdump.list'
        else:
            args.dumpmode="yaml"
            localname = 'configdump.yaml'
        args.subcmd = 'dumpdb'
        args.infile = "/hciceph/data/config.yml"
        args.authfile = "/hciceph/data/hcicephauth.crt"
        args.hostfile = "/etc/ansible/hosts"
        result = hcimodule.initprocess(args)
        if result[1] == 200:
            downfile = "/hciceph/data/config.dump"
        else:
            downfile = "/hciceph/data/error_config.dump"
    else:
        msg = "Error filename for {}".format(filename)
        result = {'msg':msg, 'operation':'download', 'func':'download'}
        result = {'Fail': result}
        return (jsonify(result), 401)
    if os.path.exists(downfile) :
        response = make_response(send_file(downfile))
        response.headers["Content-Disposition"] = "attachment; filename=" + localname + ";"
        return response
    else:
        if downfile == "/hciceph/data/error_config.dump":
            msg = "dumpdb file error"
        else:
            msg = "Can't find file {}".format(downfile)
        result = {'msg':msg, 'operation':'download', 'func':'download'}
        result = {'Fail': result}
        return (jsonify(result), 402)

op_parser = reqparse.RequestParser()
op_parser.add_argument('types', type=str, help='serivce and osd type')
op_parser.add_argument('servers', type=str, help='hostname or hostlist or all')
op_parser.add_argument('number', type=str, help='number parameter for osdnum, svcid, osdid')
op_parser.add_argument('addon', type=str, help='extra parameter for operation')
op_parser.add_argument('force', type=str, help='delete the data force')
op_parser.add_argument('zaposd', type=str, help='zap the disk')
op_parser.add_argument('password', type=str, help='password for setup ssh no password')
op_parser.add_argument('quick', type=str, help='quick for stop and delete')
op_parser.add_argument('rmosdnum', type=str, help='remove osdnum for delete osd')
op_parser.add_argument("infile", type=str, help="config input file")
op_parser.add_argument("asyncp", type=str, help="config input file")
op_parser.add_argument("custom", type=str, help="custom command for start operation")

def argsparse(args, cmd='normal'):
    if args.force:
        if args.force != 'True' and args.force != 'False':
            return False, "Error parameter for args.force"
    if args.zaposd:
        if args.zaposd != 'True' and args.zaposd != 'False':
            return False, "Error parameter for args.zaposd"
    if args.password:
        if cmd != 'setssh':
            return False, "parameter just for setssh"
    if args.quick:
        if args.quick != 'True' and args.quick != 'False':
            return False, "Error parameter for args.quick"
    if args.rmosdnum:
        if args.rmosdnum != 'True' and args.rmosdnum != 'False':
            return False, "Error parameter for args.rmosdnum"
    if args.asyncp:
        if args.asyncp != 'True' and args.asyncp != 'False':
            return False, "Error parameter for args.asyncp"
    return True, 'OK'

class checkop(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args, subcmd)
        if not status:
            return errorresult(msg)
        args.subcmd = subcmd
        result = hcimodule.checkprocess(args)
        return result

api.add_resource(checkop, '/prepare/<subcmd>')

class dbList(Resource):
    def get(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = 'list'
        args.subcmd2 = subcmd
        result = hcimodule.dbprocess(args)
        return result

class dbconfig(Resource):
    def get(self):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        args.subcmd = 'get'
        args.subcmd2 = 'config'
        result = hcimodule.dbprocess(args)
        return result

    def post(self):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        args.subcmd = 'set'
        args.subcmd2 = 'config'
        result = hcimodule.dbprocess(args)
        return result

class dbconfigmin(Resource):
    def post(self):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        args.subcmd = 'setmin'
        args.subcmd2 = 'configmin'
        result = hcimodule.dbprocess(args)
        return result

class dbOp(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = 'add'
        args.subcmd2 = subcmd
        result = hcimodule.dbprocess(args)
        return result

    def delete(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = 'del'
        args.subcmd2 = subcmd
        result = hcimodule.dbprocess(args)
        return result

class adddb(Resource):
    def post(self):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = 'add'
        if args.types in hcicom.allsvctypes:
            args.subcmd2 = hcicom.allcmddisplay[args.types]
        else:
            args.subcmd2 = args.types
        result = hcimodule.dbprocess(args)
        return result

class deldb(Resource):
    def post(self):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = 'del'
        args.subcmd2 = args.types
        result = hcimodule.dbprocess(args)
        return result

class dbnode(Resource):
    def get(self):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        args.subcmd = 'node'
        args.subcmd2 = 'list'
        result = hcimodule.dbprocess(args)
        return result

class isolate(Resource):
    def get(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)

        args.subcmd = 'isolate'
        if subcmd != 'get':
            msg = 'Just support get subcmd for this operation'
            return errorresult(msg)
        args.subcmd2 = 'get'
        
        result = hcimodule.dbprocess(args)
        return result

    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = 'isolate'
        args.subcmd2 = subcmd               #get, add, remove, clear
        result = hcimodule.dbprocess(args)
        return result

class delisolate(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = 'delisolate'
        args.subcmd2 = subcmd               #host,all
        result = hcimodule.dbprocess(args)
        return result

api.add_resource(dbList, '/db/list/<subcmd>')
api.add_resource(dbconfig, '/db/config')
api.add_resource(dbconfigmin, '/db/configmin')
api.add_resource(dbOp, '/db/oneop/<subcmd>')
api.add_resource(adddb, '/db/add')
api.add_resource(deldb, '/db/del')
api.add_resource(dbnode, '/db/node')
api.add_resource(isolate, '/db/isolate/<subcmd>')
api.add_resource(delisolate, '/db/delisolate/<subcmd>')

class ListApi(Resource):
    def get(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = subcmd
        args.image  = None
        result = hcimodule.listprocess(args)
        return result

api.add_resource(ListApi, '/list/<subcmd>')

probe_parser = reqparse.RequestParser()
probe_parser.add_argument('types', type=str, help='serivce and osd type')
probe_parser.add_argument('servers', type=str, help='hostname or hostlist or all')
probe_parser.add_argument('number', type=str, help='number parameter for osdnum, svcid, osdid')
probe_parser.add_argument('addon', type=str, help='extra parameter for operation')
probe_parser.add_argument("concise", type=str, help="config concise")
probe_parser.add_argument("updatedb", type=str, help="config updatedb")

class ProbeApi(Resource):
    def get(self, subcmd):
        args = probe_parser.parse_args()
        if args.concise:
            if args.concise != 'True' and args.concise != 'False':
                return "Error parameter for args.concise", 400
        if args.concise == 'True':
            args.concise = True
        else:
            args.concise = False
        args.subcmd = subcmd
        result = hcimodule.probeprocess(args)
        if subcmd == 'cluster-health' or subcmd == 'osdtree' or subcmd == 'etcd-health' :
            return Response(result[0])
        else:
            return result

api.add_resource(ProbeApi, '/probe/<subcmd>')

from flask import Response, make_response, send_file
@app.route('/test')
def viewlogs():
    if not verify_token():
        return 'Unauthorized Access', 400
    return Response(hcimodule.testapi())

logs_parser = reqparse.RequestParser()
logs_parser.add_argument('servers', type=str, help='hostname or hostlist or all')
logs_parser.add_argument('number', type=str, help='number parameter for osdnum, svcid, osdid')
logs_parser.add_argument('addon', type=str, help='extra parameter for operation')
logs_parser.add_argument('follow', type=str, help='extra parameter for operation')
#logs_parser.add_argument('linenum', type=str, help='extra parameter for operation')

class LogsApi(Resource):
    def get(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = logs_parser.parse_args()
        args.subcmd = subcmd
        #result = hcimodule.logsprocess(args)
        #return result
        return Response(hcimodule.logsprocess(args))

api.add_resource(LogsApi, '/logs/<subcmd>')

class OperateApi(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:  
            return errorresult(msg)
        args.subcmd = subcmd
        result = hcimodule.startprocess(args)
        return result

    def put(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = subcmd
        result = hcimodule.stopprocess(args)
        return result

    def delete(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:  
            return errorresult(msg)
        args.subcmd = subcmd
        result = hcimodule.deleteprocess(args)
        return result

class StartApi(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = subcmd
        result = hcimodule.startprocess(args)
        return result

class StopApi(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = subcmd
        result = hcimodule.stopprocess(args)
        return result

class RestartApi(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = subcmd
        result = hcimodule.restartprocess(args)
        return result

class DeleteApi(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = subcmd
        result = hcimodule.deleteprocess(args)
        return result

class RebuildApi(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = op_parser.parse_args()
        status, msg = argsparse(args)
        if not status:
            return errorresult(msg)
        args.subcmd = subcmd
        result = hcimodule.rebuildprocess(args)
        return result

clear_parser = reqparse.RequestParser()
clear_parser.add_argument('servers', type=str, help='hostname or hostlist or all')
clear_parser.add_argument('number', type=str, help='number parameter for osdnum, svcid, osdid')
clear_parser.add_argument('addon', type=str, help='extra parameter for operation')
clear_parser.add_argument("asyncp", type=str, help="config input file")
clear_parser.add_argument("mode", type=str, help="config input file")
clear_parser.add_argument("level", type=str, help="config input file")

class ClearApi(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = clear_parser.parse_args()
        if args.asyncp:
            if args.asyncp != 'True' and args.asyncp != 'False':
                msg = "Error parameter for args.asyncp"
                return errorresult(msg)
        args.subcmd = subcmd
        result = hcimodule.clearprocess(args)
        return result

api.add_resource(OperateApi, '/operate/<subcmd>')
api.add_resource(StartApi, '/start/<subcmd>')
api.add_resource(StopApi, '/stop/<subcmd>')
api.add_resource(RestartApi, '/restart/<subcmd>')
api.add_resource(DeleteApi, '/delete/<subcmd>')
api.add_resource(RebuildApi, '/rebuild/<subcmd>')
api.add_resource(ClearApi, '/clear/<subcmd>')

all_parser = reqparse.RequestParser()
all_parser.add_argument('really', type=str, required=True, help='confirm it')
all_parser.add_argument('really_really', type=str, required=True, help='confirm it')
all_parser.add_argument('cleardb', type=str, help='clear database for operation')
all_parser.add_argument('force', type=str, help='delete the data force')
all_parser.add_argument('zaposd', type=str, help='zap the disk')
all_parser.add_argument('skip', type=str, help='skip the check work for run')
all_parser.add_argument('quick', type=str, help='quick for stopcluster or delcluster work')
all_parser.add_argument('asyncp', type=str, help='quick for stopcluster or delcluster work')
all_parser.add_argument('alldata', type=str, help='clear all data')

def allargsparse(args, mode='normal'):
    if args.really:
        if args.really != 'True' and args.really != 'False':
            return False, "Error parameter for args.really"
    if args.really_really:
        if args.really_really != 'True' and args.really_really != 'False':
            return False, "Error parameter for args.really_really"
    if args.cleardb:
        if mode != 'delcluster':
            return False, "parameter just for delcluster"
        if args.cleardb != 'True' and args.cleardb != 'False':
            return False, "Error parameter for args.cleardb"
    if args.force:
        if mode != 'delcluster':
            return False, "parameter just for delcluster"
        if args.force != 'True' and args.force != 'False':
            return False, "Error parameter for args.force"
    if args.zaposd:
        if args.zaposd != 'True' and args.zaposd != 'False':
            return False, "Error parameter for args.zaposd"
    if args.skip:
        if mode != 'run':
            return False, "parameter just for run"
        if args.skip != 'True' and args.skip != 'False':
            return False, "Error parameter for args.skip"
    if args.quick:
        if mode != 'stopcluster' and mode != 'delcluster':
            return False, "parameter just for stopcluster or delcluster"
        if args.quick != 'True' and args.quick != 'False':
            return False, "Error parameter for args.quick"
    if args.alldata:
        if mode != 'delcluster':
            return False, "parameter just for delcluster"
        if args.alldata != 'True' and args.alldata != 'False':
            return False, "Error parameter for args.alldata"
    else:
        args.alldata = 'True'
    return True, 'OK'

class RunApi(Resource):
    def post(self):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = all_parser.parse_args()
        status, msg = allargsparse(args, mode='run')
        if not status:
            return errorresult(msg)
        result = hcimodule.runprocess(args)
        return result

class StopClusterApi(Resource):
    def post(self):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = all_parser.parse_args()
        status, msg = allargsparse(args, mode='stopcluster')
        if not status:
            return errorresult(msg)
        result = hcimodule.stopcluster(args)
        return result

class DelClusterApi(Resource):
    def post(self):
        if not verify_token():
            return 'Unauthorized Access', 400
        args = all_parser.parse_args()
        status, msg = allargsparse(args, mode='delcluster')
        if not status:
            return errorresult(msg)
        result = hcimodule.delcluster(args)
        return result

api.add_resource(RunApi, '/run')
api.add_resource(StopClusterApi, '/stopcluster')
api.add_resource(DelClusterApi, '/delcluster')

from library import hciConfigLib

cifs_user_parser = reqparse.RequestParser()
cifs_user_parser.add_argument('username', type=str, help='username parameter')
cifs_user_parser.add_argument('addon', type=str, help='extra parameter for operation')
cifs_user_parser.add_argument('fs', type=str, help='fs parameter')

class cifsUser(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400

        if subcmd not in ['create', 'remove', 'set']:
            msg = "Only support create/remove/set command for HTTP POST"
            return errorresult(msg)

        args = cifs_user_parser.parse_args()
        if not args.username:
            msg = "You must have specific a username for command"
            return errorresult(msg)

        args.kind = 'cephfs'
        if not args.fs:
            args.fs = 'cephfs'
        args.subcmd = subcmd
        args.debug = False
        args.verbose = 0

        result = hciConfigLib.userProcess(args)
        return result

    def get(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400

        if subcmd != 'list':
            msg = "Only support list command for HTTP GET"
            return errorresult(msg)

        args = cifs_user_parser.parse_args()
        args.kind = 'cephfs'
        if not args.fs:
            args.fs = 'cephfs'

        args.subcmd = subcmd
        args.debug = False
        args.verbose = 0
        #args.Format = 'text'
        #args.quiet = False

        result = hciConfigLib.userProcess(args)
        return result

cifs_group_parser = reqparse.RequestParser()
cifs_group_parser.add_argument('groupname', type=str, help='groupname parameter')
cifs_group_parser.add_argument('fs', type=str, help='fs parameter')
cifs_group_parser.add_argument('users', type=str, help='group users parameter')

class cifsGroup(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400

        if subcmd not in ['create', 'remove', 'set', 'adduser', 'rmuser']:
            msg = "Only support create/remove/set/adduser/rmuser command for HTTP POST"
            return errorresult(msg)

        args = cifs_group_parser.parse_args()
        if not args.groupname:
            msg = "You must have specific a groupname for command"
            return errorresult(msg)

        args.kind = 'cephfs'
        if not args.fs:
            args.fs = 'cephfs'
        args.subcmd = subcmd
        args.debug = False
        args.verbose = 0

        result = hciConfigLib.groupProcess(args)
        return result

    def get(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400

        if subcmd != 'list':
            msg = "Only support list command for HTTP GET"
            return errorresult(msg)

        args = cifs_group_parser.parse_args()
        args.kind = 'cephfs'
        if not args.fs:
            args.fs = 'cephfs'

        args.subcmd = subcmd
        args.debug = False
        args.verbose = 0
        #args.Format = 'text'
        #args.quiet = False

        result = hciConfigLib.groupProcess(args)
        return result

cifs_share_parser = reqparse.RequestParser()
cifs_share_parser.add_argument('dirname', type=str, help='dirname parameter')
cifs_share_parser.add_argument('addon', type=str, help='extra parameter for operation')
cifs_share_parser.add_argument('fs', type=str, help='fs parameter')
cifs_share_parser.add_argument('writeuser', type=str, help='write parameter')
cifs_share_parser.add_argument('readuser', type=str, help='readuser parameter')

class cifsShare(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400

        if subcmd not in ['create', 'remove', 'set', 'adduser', 'rmuser']:
            msg = "Only support create/remove/set/adduser/rmuser command for HTTP POST"
            return errorresult(msg)

        args = cifs_share_parser.parse_args()
        if not args.dirname:
            msg = "You must have specific a groupname for command"
            return errorresult(msg)

        args.kind = 'cephfs'
        if not args.fs:
            args.fs = 'cephfs'
        args.subcmd = subcmd
        args.debug = False
        args.verbose = 0

        result = hciConfigLib.shareDirProcess(args)
        return result

    def get(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400

        if subcmd != 'list':
            msg = "Only support list command for HTTP GET"
            return errorresult(msg)

        args = cifs_share_parser.parse_args()
        args.kind = 'cephfs'
        if not args.fs:
            args.fs = 'cephfs'

        args.subcmd = subcmd
        args.debug = False
        args.verbose = 0
        #args.Format = 'text'
        #args.quiet = False

        result = hciConfigLib.shareDirProcess(args)
        return result

api.add_resource(cifsUser, '/cifsuser/<subcmd>')
api.add_resource(cifsGroup, '/cifsgroup/<subcmd>')
api.add_resource(cifsShare, '/cifsshare/<subcmd>')

dash_parser = reqparse.RequestParser()
dash_parser.add_argument('user', type=str, help='user parameter')
dash_parser.add_argument('passwd', type=str, help='password parameter')
dash_parser.add_argument('server', type=str, help='hostname for grafana')
dash_parser.add_argument('force', type=str, help='force reinit')
dash_parser.add_argument("view", type=str, help="onlyview")

class dashOp(Resource):
    def post(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400

        if subcmd not in ['init', 'start', 'stop', 'initrgw', 'initnfs', 'initigw', 'initmirror', 'initgrafana', 'initall']:
            msg = "Only support create/remove/set command for HTTP POST"
            return errorresult(msg)

        args = dash_parser.parse_args()

        args.subcmd = subcmd
        args.debug = False
        args.verbose = 0

        args.subcmd = subcmd
        result = hcimodule.dashprocess(args)
        return result

    def get(self, subcmd):
        if not verify_token():
            return 'Unauthorized Access', 400

        if subcmd != 'status':
            msg = "Only support status command for HTTP GET"
            return errorresult(msg)

        args = dash_parser.parse_args()

        args.subcmd = subcmd
        args.debug = False
        args.verbose = 0

        args.subcmd = subcmd
        result = hcimodule.dashprocess(args)
        return result

api.add_resource(dashOp, '/dash/<subcmd>')

import sys
checkauth = True
if os.path.exists('/tmp/noauth'):
    checkauth = False

if __name__ == '__main__':
    if not os.path.exists('db.sqlite'):
        db.create_all()
    #app.run(debug=False, threaded=True)
    app.run(debug=True, threaded=True)
    #app.run(debug=True)

