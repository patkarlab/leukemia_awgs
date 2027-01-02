FROM localhost/leukemia_awgs/base:1
USER 0:0
# savana: its packages stand in assets/software/savana.packages.tsv
COPY ["/home/hemat/anaconda3/envs/savana", "/home/hemat/anaconda3/envs/savana/"]
ENV CONDA_DEFAULT_ENV="savana"
ENV CONDA_PREFIX="/home/hemat/anaconda3/envs/savana"
ENV GSETTINGS_SCHEMA_DIR="/home/hemat/anaconda3/envs/savana/share/glib-2.0/schemas"
ENV PATH="/home/hemat/anaconda3/envs/savana/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
CMD ["/bin/bash"]
