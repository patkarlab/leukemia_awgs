FROM localhost/leukemia_awgs/base:1
USER 0:0
# nanomonsv: its packages stand in assets/software/nanomonsv.packages.tsv
COPY ["/home/hemat/anaconda3/envs/nanomonsv", "/home/hemat/anaconda3/envs/nanomonsv/"]
ENV CONDA_DEFAULT_ENV="nanomonsv"
ENV CONDA_PREFIX="/home/hemat/anaconda3/envs/nanomonsv"
ENV PATH="/home/hemat/anaconda3/envs/nanomonsv/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
CMD ["/bin/bash"]
