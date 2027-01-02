FROM localhost/leukemia_awgs/base:1
USER 0:0
# targeted-seq: its packages stand in assets/software/targeted-seq.packages.tsv
COPY ["/home/hemat/anaconda3/envs/targeted-seq", "/home/hemat/anaconda3/envs/targeted-seq/"]
ENV CONDA_DEFAULT_ENV="targeted-seq"
ENV CONDA_PREFIX="/home/hemat/anaconda3/envs/targeted-seq"
ENV GSETTINGS_SCHEMA_DIR="/home/hemat/anaconda3/envs/targeted-seq/share/glib-2.0/schemas"
ENV JAVA_HOME="/home/hemat/anaconda3/envs/targeted-seq/lib/jvm"
ENV JAVA_LD_LIBRARY_PATH="/home/hemat/anaconda3/envs/targeted-seq/lib/jvm/lib/server"
ENV PATH="/home/hemat/anaconda3/envs/targeted-seq/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
ENV RSTUDIO_WHICH_R="/home/hemat/anaconda3/envs/targeted-seq/bin/R"
ENV XML_CATALOG_FILES="file:///home/hemat/anaconda3/envs/targeted-seq/etc/xml/catalog file:///etc/xml/catalog"
CMD ["/bin/bash"]
