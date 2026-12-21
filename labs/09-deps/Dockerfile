FROM python:3.13-slim
WORKDIR /lab

# 1) PyPI から Flask を入れます
RUN pip install --no-cache-dir "flask==3.1.*"

# 2) 社内パッケージ置き場(packages/)のライブラリを、置いてあるすべてのバージョンについて wheel(配布用の形)にしておきます
COPY packages/ /build/packages/
#    (同じ名前のパッケージの別バージョンは pip に一度に渡せないので、1つずつ作ります)
RUN for pkg in /build/packages/*/; do pip wheel --no-cache-dir --no-deps -w /wheelhouse "$pkg" || exit 1; done \
 && rm -rf /build

# 3) requirements.txt に書かれたバージョンを入れます。
#    --no-index: PyPI は見に行かず、社内パッケージ置き場(/wheelhouse)だけから入れます。
#    (同じ名前のパッケージを PyPI に置かれて、そちらが入ってしまう「依存関係の取り違え」を防ぐため)
COPY requirements.txt ura-requirements.txt ./
RUN pip install --no-cache-dir --no-index --find-links /wheelhouse -r requirements.txt \
 && pip install --no-cache-dir --no-index --find-links /wheelhouse -r ura-requirements.txt

COPY . .
# 資料置き場(/srv/docshare/files)と、そのとなりのアーカイブ(/srv/docshare/files-archive)、管理者ページのフラグを置きます
# (root の持ち物・読み取りのみ)
RUN mkdir -p /srv/docshare /opt/docshare \
 && mv /lab/data/files /srv/docshare/files \
 && mv /lab/secret/files-archive /srv/docshare/files-archive \
 && mv /lab/secret/admin-flag.txt /opt/docshare/admin-flag.txt \
 && mkdir -p /opt/docshare/ura \
 && mv /lab/secret/ura_notes.txt /opt/docshare/ura/notes.txt \
 && chmod -R a+rX,go-w /srv/docshare /opt/docshare \
 && find /srv/docshare /opt/docshare -type f -exec chmod 444 {} + \
 && rm -rf /lab/secret /lab/data /lab/packages \
 && useradd --no-create-home labuser
USER labuser
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8009 8019
# DocShare(8009)と、模擬の脆弱性データベース(8019)の2つを起動します。中身は run.sh を見てください
CMD ["sh", "run.sh"]
